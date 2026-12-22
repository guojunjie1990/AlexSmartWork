package main

import (
	"database/sql"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	_ "modernc.org/sqlite"
)

type resp map[string]any

type orcaNotifyOptions struct {
	enabled      bool
	to           string
	subject      string
	evidence     string
	taskID       string
	dispatchID   string
	senderHandle string
}

func firstNonEmpty(values ...string) string {
	for _, v := range values {
		if strings.TrimSpace(v) != "" {
			return v
		}
	}
	return ""
}

func outJSON(v resp) {
	b, _ := json.MarshalIndent(v, "", "  ")
	fmt.Println(string(b))
}

func fail(msg string) {
	b, _ := json.Marshal(resp{"ok": false, "error": msg})
	fmt.Fprintln(os.Stderr, string(b))
	os.Exit(1)
}

func openDB(dbPath string) *sql.DB {
	if dbPath == "" {
		fail("--db is required")
	}
	abs, err := filepath.Abs(dbPath)
	if err != nil {
		fail("invalid db path: " + err.Error())
	}
	if err := os.MkdirAll(filepath.Dir(abs), 0o755); err != nil {
		fail("mkdir failed: " + err.Error())
	}
	dsn := abs + "?_pragma=journal_mode(WAL)&_pragma=busy_timeout(5000)&_pragma=foreign_keys(1)"
	db, err := sql.Open("sqlite", dsn)
	if err != nil {
		fail("open db failed: " + err.Error())
	}
	db.SetMaxOpenConns(1)
	return db
}

func initSchema(db *sql.DB) error {
	schema := `
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS members (
  name TEXT PRIMARY KEY,
  role TEXT NOT NULL,
  owns_paths TEXT NOT NULL DEFAULT '',
  shared_resources TEXT NOT NULL DEFAULT '',
  last_read_seq INTEGER NOT NULL DEFAULT 0,
  wait_since INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'active',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
  task_id TEXT NOT NULL,
  attempt_id INTEGER NOT NULL,
  owner TEXT NOT NULL,
  state TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (task_id, attempt_id)
);
CREATE TABLE IF NOT EXISTS messages (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  request_id TEXT NOT NULL UNIQUE,
  ts TEXT NOT NULL,
  author TEXT NOT NULL,
  kind TEXT NOT NULL,
  task_id TEXT NOT NULL DEFAULT '',
  attempt_id INTEGER NOT NULL DEFAULT 0,
  mentions TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL
);
`
	_, err := db.Exec(schema)
	return err
}

func nowISO() string {
	return time.Now().Format(time.RFC3339)
}

func containsMention(mentions, agent string) bool {
	if mentions == "" {
		return false
	}
	for _, p := range strings.Split(mentions, ",") {
		m := strings.TrimPrefix(strings.TrimSpace(p), "@")
		if strings.EqualFold(m, agent) || strings.EqualFold(m, "all") {
			return true
		}
	}
	return false
}

func maybeNotifyOrca(opts orcaNotifyOptions, kind, task, from, body string, seq, attempt int64) (bool, string) {
	if !opts.enabled {
		return false, ""
	}
	msg := fmt.Sprintf("[board seq=%d task=%s attempt=%d from=%s] %s", seq, task, attempt, from, body)
	subject := firstNonEmpty(opts.subject, fmt.Sprintf("[%s] task=%s seq=%d", kind, task, seq))
	if opts.evidence != "" {
		msg += "\nEvidence: " + opts.evidence
	}

	args := []string{"orchestration", "send"}
	switch kind {
	case "done":
		if opts.taskID == "" || opts.dispatchID == "" {
			return false, "missing Orca Dispatch IDs: pass --orca-task-id and --orca-dispatch-id for --kind done"
		}
		args = append(args, "--type", "worker_done", "--outcome", "succeeded", "--task-id", opts.taskID, "--dispatch-id", opts.dispatchID)
	case "msg", "verify", "stall":
		// Ordinary mail can use an explicit terminal handle, orca_session_id,
		// dispatch:<id>, run:<id>, or the caller's active Dispatch coordinator.
		if target := firstNonEmpty(opts.to, os.Getenv("ORCA_COORDINATOR_HANDLE")); target != "" {
			args = append(args, "--to", target)
		}
		messageType := "status"
		switch kind {
		case "msg":
			messageType = "question"
		case "verify":
			// merge_ready wakes the recipient; PASS/FAIL remains in the board body.
			messageType = "merge_ready"
		}
		args = append(args, "--type", messageType)
	default:
		return false, ""
	}
	if sender := firstNonEmpty(opts.senderHandle, os.Getenv("ORCA_TERMINAL_HANDLE")); sender != "" {
		args = append(args, "--from", sender)
	}
	args = append(args, "--subject", subject, "--body", msg)

	orcaCLI := firstNonEmpty(os.Getenv("ORCA_CLI_COMMAND"), "orca")
	cmd := exec.Command(orcaCLI, args...)
	out, err := cmd.CombinedOutput()
	if err != nil {
		return false, strings.TrimSpace(string(out)) + " (" + err.Error() + ")"
	}
	return true, strings.TrimSpace(string(out))
}

func main() {
	if len(os.Args) < 2 {
		fail("usage: boardctl <init|member-add|attempt-new|post|read|wait-check|merge-check|status> [flags]")
	}
	cmd := os.Args[1]
	args := os.Args[2:]

	switch cmd {
	case "init":
		fs := flag.NewFlagSet("init", flag.ExitOnError)
		dbPath := fs.String("db", "", "sqlite db path")
		task := fs.String("task", "", "task slug")
		mode := fs.String("mode", "swarm", "solo|batch|swarm")
		_ = fs.Parse(args)
		db := openDB(*dbPath)
		defer db.Close()
		if err := initSchema(db); err != nil {
			fail(err.Error())
		}
		_, _ = db.Exec(`INSERT OR REPLACE INTO meta(key,value) VALUES('task',?),('mode',?),('created_at',?)`, *task, *mode, nowISO())
		outJSON(resp{"ok": true, "db": *dbPath, "task": *task, "mode": *mode})

	case "member-add":
		fs := flag.NewFlagSet("member-add", flag.ExitOnError)
		dbPath := fs.String("db", "", "sqlite db path")
		name := fs.String("name", "", "member name")
		role := fs.String("role", "worker", "coordinator|worker|verifier|monitor")
		owns := fs.String("owns", "", "owned path prefixes")
		res := fs.String("resources", "", "shared resources")
		_ = fs.Parse(args)
		if *name == "" {
			fail("--name is required")
		}
		db := openDB(*dbPath)
		defer db.Close()
		_, err := db.Exec(`
INSERT INTO members(name, role, owns_paths, shared_resources, status, updated_at)
VALUES(?,?,?,?, 'active', ?)
ON CONFLICT(name) DO UPDATE SET role=excluded.role, owns_paths=excluded.owns_paths, shared_resources=excluded.shared_resources, status='active', updated_at=excluded.updated_at`,
			*name, *role, *owns, *res, nowISO())
		if err != nil {
			fail(err.Error())
		}
		outJSON(resp{"ok": true, "name": *name, "role": *role, "owns_paths": *owns, "shared_resources": *res})

	case "attempt-new":
		fs := flag.NewFlagSet("attempt-new", flag.ExitOnError)
		dbPath := fs.String("db", "", "sqlite db path")
		task := fs.String("task", "", "task slug")
		owner := fs.String("owner", "", "worker name")
		_ = fs.Parse(args)
		if *task == "" || *owner == "" {
			fail("--task and --owner are required")
		}
		db := openDB(*dbPath)
		defer db.Close()
		tx, err := db.Begin()
		if err != nil {
			fail(err.Error())
		}
		defer tx.Rollback()
		var maxID int64
		_ = tx.QueryRow(`SELECT COALESCE(MAX(attempt_id),0) FROM attempts WHERE task_id=?`, *task).Scan(&maxID)
		nextID := maxID + 1
		_, _ = tx.Exec(`UPDATE attempts SET state='superseded' WHERE task_id=? AND state='active'`, *task)
		if _, err := tx.Exec(`INSERT INTO attempts(task_id, attempt_id, owner, state, created_at) VALUES(?,?,?,'active',?)`,
			*task, nextID, *owner, nowISO()); err != nil {
			fail(err.Error())
		}
		if err := tx.Commit(); err != nil {
			fail(err.Error())
		}
		outJSON(resp{"ok": true, "task": *task, "attempt_id": nextID, "owner": *owner, "state": "active"})

	case "post":
		fs := flag.NewFlagSet("post", flag.ExitOnError)
		dbPath := fs.String("db", "", "sqlite db path")
		author := fs.String("from", "", "author name")
		kind := fs.String("kind", "msg", "brief|msg|done|verify|stall")
		task := fs.String("task", "", "task slug")
		attempt := fs.Int64("attempt", 0, "attempt id")
		reqID := fs.String("req-id", "", "idempotency key")
		mentions := fs.String("mentions", "", "comma-separated target names")
		body := fs.String("body", "", "message body")
		notifyOrca := fs.Bool("notify-orca", false, "send notification via orca orchestration send")
		orcaTo := fs.String("orca-to", "", "ordinary mail target: terminal handle, orca_session_id:<id>, run:<id> or dispatch:<id>; empty uses the active Dispatch coordinator")
		orcaSubject := fs.String("orca-subject", "", "subject for orca orchestration send")
		orcaEvidence := fs.String("orca-evidence", "", "evidence appended to the ordinary board notification body")
		orcaTaskID := fs.String("orca-task-id", "", "Orca Task ID required for --kind done with --notify-orca")
		orcaDispatchID := fs.String("orca-dispatch-id", "", "Orca Dispatch ID required for --kind done with --notify-orca")
		orcaFrom := fs.String("orca-from", "", "Orca sender handle; defaults to ORCA_TERMINAL_HANDLE when set")
		_ = fs.Parse(args)
		if *author == "" || *reqID == "" {
			fail("--from and --req-id are required")
		}
		db := openDB(*dbPath)
		defer db.Close()

		var existingSeq int64
		err := db.QueryRow(`SELECT seq FROM messages WHERE request_id=?`, *reqID).Scan(&existingSeq)
		if err == nil {
			outJSON(resp{"ok": true, "duplicate": true, "seq": existingSeq, "request_id": *reqID, "notified_orca": false})
			return
		}
		if !errors.Is(err, sql.ErrNoRows) {
			fail(err.Error())
		}

		res, err := db.Exec(`INSERT INTO messages(request_id, ts, author, kind, task_id, attempt_id, mentions, body) VALUES(?,?,?,?,?,?,?,?)`,
			*reqID, nowISO(), *author, *kind, *task, *attempt, *mentions, *body)
		if err != nil {
			fail(err.Error())
		}
		seq, _ := res.LastInsertId()

		notified, notifyOut := maybeNotifyOrca(orcaNotifyOptions{
			enabled:      *notifyOrca,
			to:           *orcaTo,
			subject:      *orcaSubject,
			evidence:     *orcaEvidence,
			taskID:       *orcaTaskID,
			dispatchID:   *orcaDispatchID,
			senderHandle: *orcaFrom,
		}, *kind, *task, *author, *body, seq, *attempt)
		outJSON(resp{
			"ok":            true,
			"duplicate":     false,
			"seq":           seq,
			"request_id":    *reqID,
			"notified_orca": notified,
			"notify_output": notifyOut,
		})

	case "read":
		fs := flag.NewFlagSet("read", flag.ExitOnError)
		dbPath := fs.String("db", "", "sqlite db path")
		agent := fs.String("agent", "", "reader name")
		since := fs.Int64("since", 0, "read seq > since")
		limit := fs.Int("limit", 20, "max messages")
		_ = fs.Parse(args)
		db := openDB(*dbPath)
		defer db.Close()
		rows, err := db.Query(`SELECT seq, ts, author, kind, task_id, attempt_id, mentions, body FROM messages WHERE seq > ? ORDER BY seq ASC LIMIT ?`, *since, *limit)
		if err != nil {
			fail(err.Error())
		}
		defer rows.Close()
		msgs := make([]resp, 0)
		lastSeq := *since
		for rows.Next() {
			var seq, att int64
			var ts, author, kind, taskID, mentions, body string
			if err := rows.Scan(&seq, &ts, &author, &kind, &taskID, &att, &mentions, &body); err != nil {
				fail(err.Error())
			}
			msgs = append(msgs, resp{
				"seq": seq, "ts": ts, "author": author, "kind": kind,
				"task_id": taskID, "attempt_id": att, "mentions": mentions, "body": body,
			})
			lastSeq = seq
		}
		if *agent != "" && lastSeq > *since {
			_, _ = db.Exec(`UPDATE members SET last_read_seq=MAX(last_read_seq, ?), updated_at=? WHERE name=?`, lastSeq, nowISO(), *agent)
		}
		outJSON(resp{"ok": true, "agent": *agent, "last_seq": lastSeq, "count": len(msgs), "messages": msgs})

	case "wait-check":
		fs := flag.NewFlagSet("wait-check", flag.ExitOnError)
		dbPath := fs.String("db", "", "sqlite db path")
		agent := fs.String("agent", "", "agent name")
		waitSince := fs.Int64("wait-since", 0, "cursor")
		_ = fs.Parse(args)
		if *agent == "" {
			fail("--agent is required")
		}
		db := openDB(*dbPath)
		defer db.Close()
		var head int64
		_ = db.QueryRow(`SELECT COALESCE(MAX(seq),0) FROM messages`).Scan(&head)
		rows, err := db.Query(`SELECT seq, author, kind, mentions FROM messages WHERE seq > ? ORDER BY seq ASC`, *waitSince)
		if err != nil {
			fail(err.Error())
		}
		defer rows.Close()
		unreadMentions := make([]int64, 0)
		unreadTotal := 0
		for rows.Next() {
			var seq int64
			var author, kind, mentions string
			_ = rows.Scan(&seq, &author, &kind, &mentions)
			if strings.EqualFold(author, *agent) {
				continue
			}
			unreadTotal++
			if containsMention(mentions, *agent) {
				unreadMentions = append(unreadMentions, seq)
			}
		}
		_, _ = db.Exec(`UPDATE members SET wait_since=MAX(wait_since, ?), updated_at=? WHERE name=?`, *waitSince, nowISO(), *agent)
		outJSON(resp{
			"ok":              true,
			"agent":           *agent,
			"head_seq":        head,
			"wait_since":      *waitSince,
			"has_unread":      len(unreadMentions) > 0,
			"unread_total":    unreadTotal,
			"unread_mentions": unreadMentions,
		})

	case "merge-check":
		fs := flag.NewFlagSet("merge-check", flag.ExitOnError)
		dbPath := fs.String("db", "", "sqlite db path")
		task := fs.String("task", "", "task slug")
		attempt := fs.Int64("attempt", 0, "attempt id to merge")
		reqVerify := fs.Bool("require-verify", true, "require verifier PASS")
		_ = fs.Parse(args)
		db := openDB(*dbPath)
		defer db.Close()
		var latestAttempt int64
		var state string
		err := db.QueryRow(`SELECT attempt_id, state FROM attempts WHERE task_id=? ORDER BY attempt_id DESC LIMIT 1`, *task).Scan(&latestAttempt, &state)
		if err != nil {
			fail("no attempt found for task: " + *task)
		}
		if *attempt != latestAttempt || state != "active" {
			outJSON(resp{"ok": false, "reason": "stale_attempt", "latest_attempt": latestAttempt, "requested_attempt": *attempt, "state": state})
			return
		}
		if *reqVerify {
			var body string
			err := db.QueryRow(`SELECT body FROM messages WHERE kind='verify' AND task_id=? AND attempt_id=? ORDER BY seq DESC LIMIT 1`, *task, *attempt).Scan(&body)
			if err != nil || !strings.HasPrefix(strings.ToUpper(strings.TrimSpace(body)), "PASS") {
				outJSON(resp{"ok": false, "reason": "verify_not_passed", "latest_verify": body})
				return
			}
		}
		outJSON(resp{"ok": true, "task": *task, "attempt_id": *attempt, "merge_allowed": true})

	case "status":
		fs := flag.NewFlagSet("status", flag.ExitOnError)
		dbPath := fs.String("db", "", "sqlite db path")
		_ = fs.Parse(args)
		db := openDB(*dbPath)
		defer db.Close()
		var head int64
		_ = db.QueryRow(`SELECT COALESCE(MAX(seq),0) FROM messages`).Scan(&head)
		rows, err := db.Query(`SELECT name, role, owns_paths, shared_resources, last_read_seq, wait_since, status FROM members ORDER BY name`)
		if err != nil {
			fail(err.Error())
		}
		defer rows.Close()
		members := make([]resp, 0)
		for rows.Next() {
			var name, role, owns, res, st string
			var lrs, ws int64
			_ = rows.Scan(&name, &role, &owns, &res, &lrs, &ws, &st)
			members = append(members, resp{"name": name, "role": role, "owns_paths": owns, "shared_resources": res, "last_read_seq": lrs, "wait_since": ws, "status": st})
		}
		outJSON(resp{"ok": true, "head_seq": head, "members": members})

	default:
		fail("unknown command: " + cmd)
	}
}
