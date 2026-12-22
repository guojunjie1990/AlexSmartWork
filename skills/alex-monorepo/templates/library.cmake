# Example CMakeLists.txt for a platform library
# Location: platform/core/CMakeLists.txt

cmake_minimum_required(VERSION 3.25)

# Define the library target
add_library(platform_core STATIC)

# Specify source files explicitly (do not use GLOB)
target_sources(platform_core
    PRIVATE
        src/Application.cpp
        src/Logger.cpp
        src/Config.cpp
        src/Database.cpp
    PUBLIC
        FILE_SET HEADERS
        BASE_DIRS include
        FILES
            include/platform/core/Application.h
            include/platform/core/Logger.h
            include/platform/core/Config.h
            include/platform/core/Database.h
)

# Include directories
target_include_directories(platform_core
    PUBLIC
        $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
        $<INSTALL_INTERFACE:include>
    PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/src
)

# Link dependencies
# PUBLIC: Exposed to consumers (in public headers)
# PRIVATE: Internal only (not exposed)
target_link_libraries(platform_core
    PUBLIC
        Qt6::Core
        Qt6::Network
    PRIVATE
        spdlog::spdlog
        fmt::fmt
        nlohmann_json::nlohmann_json
)

# Compile definitions
target_compile_definitions(platform_core
    PUBLIC
        PLATFORM_CORE_VERSION="${PROJECT_VERSION}"
    PRIVATE
        $<$<CONFIG:Debug>:PLATFORM_DEBUG>
)

# Set target properties
set_target_properties(platform_core PROPERTIES
    OUTPUT_NAME "PlatformCore"
    VERSION ${PROJECT_VERSION}
    SOVERSION ${PROJECT_VERSION_MAJOR}
    POSITION_INDEPENDENT_CODE ON
)

# Precompiled headers (reuse across multiple targets)
target_precompile_headers(platform_core
    PUBLIC
        <QObject>
        <QString>
        <QVector>
        <QMap>
        <QList>
        <memory>
        <vector>
        <string>
        <algorithm>
)

# Warnings
if(MSVC)
    target_compile_options(platform_core PRIVATE /W4 /WX)
else()
    target_compile_options(platform_core PRIVATE -Wall -Wextra -Werror)
endif()

# Install rules (for packaging)
install(TARGETS platform_core
    EXPORT PlatformCoreTargets
    LIBRARY DESTINATION lib
    ARCHIVE DESTINATION lib
    FILE_SET HEADERS
)

install(EXPORT PlatformCoreTargets
    FILE PlatformCoreTargets.cmake
    NAMESPACE Platform::
    DESTINATION lib/cmake/PlatformCore
)

# Generate config files for find_package()
include(CMakePackageConfigHelpers)
write_basic_package_version_file(
    "${CMAKE_CURRENT_BINARY_DIR}/PlatformCoreConfigVersion.cmake"
    VERSION ${PROJECT_VERSION}
    COMPATIBILITY SameMajorVersion
)

install(FILES
    "${CMAKE_CURRENT_BINARY_DIR}/PlatformCoreConfigVersion.cmake"
    DESTINATION lib/cmake/PlatformCore
)
