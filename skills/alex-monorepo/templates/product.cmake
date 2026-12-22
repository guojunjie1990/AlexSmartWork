# Example CMakeLists.txt for a product application
# Location: products/product-a/CMakeLists.txt

cmake_minimum_required(VERSION 3.25)

# Define the executable target
add_executable(product_a)

# Specify source files explicitly
target_sources(product_a
    PRIVATE
        src/main.cpp
        src/MainWindow.cpp
        src/MainWindow.h
        src/MainWindow.ui
        src/SettingsDialog.cpp
        src/SettingsDialog.h
        resources/resources.qrc
)

# Link platform libraries and Qt modules
target_link_libraries(product_a
    PRIVATE
        platform_core
        platform_components
        platform_utils
        shared_widgets
        Qt6::Widgets
        Qt6::Gui
        Qt6::Network
)

# Product-specific compile definitions
target_compile_definitions(product_a
    PRIVATE
        PRODUCT_NAME="Product A"
        PRODUCT_VERSION="${PROJECT_VERSION}"
        ORGANIZATION_NAME="My Company"
        ORGANIZATION_DOMAIN="example.com"
)

# Reuse precompiled headers from platform
target_precompile_headers(product_a REUSE_FROM platform_core)

# Platform-specific configurations
if(WIN32)
    # Windows application icon and metadata
    target_sources(product_a PRIVATE resources/app.rc)

    # GUI application (no console window)
    set_target_properties(product_a PROPERTIES
        WIN32_EXECUTABLE TRUE
    )

    # Deploy Qt DLLs post-build (development)
    add_custom_command(TARGET product_a POST_BUILD
        COMMAND ${CMAKE_COMMAND} -E copy_if_different
            $<TARGET_FILE:Qt6::Core>
            $<TARGET_FILE:Qt6::Gui>
            $<TARGET_FILE:Qt6::Widgets>
            $<TARGET_FILE_DIR:product_a>
        COMMENT "Copying Qt DLLs to output directory"
    )

    # Use windeployqt for full deployment
    find_program(WINDEPLOYQT_EXECUTABLE windeployqt HINTS "${Qt6_DIR}/../../../bin")
    if(WINDEPLOYQT_EXECUTABLE)
        add_custom_command(TARGET product_a POST_BUILD
            COMMAND ${WINDEPLOYQT_EXECUTABLE} --no-compiler-runtime --no-system-d3d-compiler $<TARGET_FILE:product_a>
            COMMENT "Running windeployqt"
        )
    endif()

elseif(APPLE)
    # macOS application bundle
    set_target_properties(product_a PROPERTIES
        MACOSX_BUNDLE TRUE
        MACOSX_BUNDLE_INFO_PLIST ${CMAKE_CURRENT_SOURCE_DIR}/resources/Info.plist.in
        MACOSX_BUNDLE_BUNDLE_NAME "Product A"
        MACOSX_BUNDLE_GUI_IDENTIFIER "com.example.product-a"
        MACOSX_BUNDLE_ICON_FILE "AppIcon.icns"
        MACOSX_BUNDLE_SHORT_VERSION_STRING ${PROJECT_VERSION}
        MACOSX_BUNDLE_BUNDLE_VERSION ${PROJECT_VERSION}
    )

    # Copy icon to bundle
    set(MACOSX_BUNDLE_ICON ${CMAKE_CURRENT_SOURCE_DIR}/resources/AppIcon.icns)
    target_sources(product_a PRIVATE ${MACOSX_BUNDLE_ICON})
    set_source_files_properties(${MACOSX_BUNDLE_ICON} PROPERTIES
        MACOSX_PACKAGE_LOCATION Resources
    )

    # Use macdeployqt for full deployment
    find_program(MACDEPLOYQT_EXECUTABLE macdeployqt HINTS "${Qt6_DIR}/../../../bin")
    if(MACDEPLOYQT_EXECUTABLE)
        add_custom_command(TARGET product_a POST_BUILD
            COMMAND ${MACDEPLOYQT_EXECUTABLE} $<TARGET_BUNDLE_DIR:product_a> -always-overwrite
            COMMENT "Running macdeployqt"
        )
    endif()

elseif(UNIX)
    # Linux desktop integration
    install(FILES resources/product-a.desktop
        DESTINATION share/applications
    )
    install(FILES resources/product-a.png
        DESTINATION share/icons/hicolor/256x256/apps
    )
endif()

# Warnings
if(MSVC)
    target_compile_options(product_a PRIVATE /W4)
else()
    target_compile_options(product_a PRIVATE -Wall -Wextra)
endif()

# Install rules
install(TARGETS product_a
    RUNTIME DESTINATION bin
    BUNDLE DESTINATION .
)

# CPack configuration (for installers)
if(WIN32)
    set(CPACK_GENERATOR "NSIS;ZIP")
elseif(APPLE)
    set(CPACK_GENERATOR "DragNDrop")
else()
    set(CPACK_GENERATOR "DEB;TGZ")
endif()

set(CPACK_PACKAGE_NAME "Product-A")
set(CPACK_PACKAGE_VENDOR "My Company")
set(CPACK_PACKAGE_DESCRIPTION_SUMMARY "Product A - Professional Solution")
set(CPACK_PACKAGE_VERSION ${PROJECT_VERSION})
set(CPACK_PACKAGE_INSTALL_DIRECTORY "ProductA")

include(CPack)
