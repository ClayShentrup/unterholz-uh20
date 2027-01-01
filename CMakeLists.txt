cmake_minimum_required(VERSION 3.22)
project(UnterholzUH20 VERSION 0.6.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "")
# Rootstock v0.1.0 (extern/rootstock): the shared amp framework's half-band resamplers, ADAA and guards, header-only
add_subdirectory(extern/rootstock)
link_libraries(rootstock::dsp)
# the power section's oversampling inside the 8x loop: the shipping value is UH20_POWER_OS's default in UH20Engine.h (one line,
# shared by the plug-in, the CLIs and the WASM build); set this only to try another (1, 2 or 4)
set(UH20_POWER_OS "" CACHE STRING "override the power-section oversampling factor (1, 2 or 4)")
if(UH20_POWER_OS)
    add_compile_definitions(UH20_POWER_OS=${UH20_POWER_OS})
endif()

add_subdirectory(JUCE)
add_subdirectory(clap-juce-extensions EXCLUDE_FROM_ALL)

juce_add_plugin(UnterholzUH20
    COMPANY_NAME "Unterholz"
    COMPANY_WEBSITE "https://github.com/ClayShentrup/unterholz-uh20"
    BUNDLE_ID com.unterholz.uh20
    PLUGIN_MANUFACTURER_CODE Untz
    PLUGIN_CODE Uh20
    FORMATS VST3 AU Standalone
    PRODUCT_NAME "Unterholz UH-20"
    DESCRIPTION "JFET guitar amp: one voice from studio clean to singing lead"
    IS_SYNTH FALSE
    NEEDS_MIDI_INPUT FALSE
    NEEDS_MIDI_OUTPUT FALSE
    EDITOR_WANTS_KEYBOARD_FOCUS FALSE
    COPY_PLUGIN_AFTER_BUILD FALSE
    VST3_CATEGORIES Fx Distortion
    AU_MAIN_TYPE kAudioUnitType_Effect
    MICROPHONE_PERMISSION_ENABLED TRUE
    MICROPHONE_PERMISSION_TEXT "The standalone app needs audio input to process your guitar.")

target_sources(UnterholzUH20 PRIVATE source/PluginProcessor.cpp source/PluginEditor.cpp)
target_compile_definitions(UnterholzUH20 PUBLIC JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 JUCE_VST3_CAN_REPLACE_VST2=0)
target_link_libraries(UnterholzUH20
    PRIVATE juce::juce_audio_utils
    PUBLIC juce::juce_recommended_config_flags juce::juce_recommended_lto_flags juce::juce_recommended_warning_flags)

clap_juce_extensions_plugin(TARGET UnterholzUH20
    CLAP_ID "com.unterholz.uh20"
    CLAP_FEATURES audio-effect distortion mono)

# tools
juce_add_console_app(uh20_screenshot PRODUCT_NAME "uh20_screenshot")
target_sources(uh20_screenshot PRIVATE tools/screenshot.cpp source/PluginProcessor.cpp source/PluginEditor.cpp)
target_compile_definitions(uh20_screenshot PRIVATE JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 UH20_NO_PLUGIN_ENTRY=1)
target_link_libraries(uh20_screenshot PRIVATE juce::juce_audio_utils juce::juce_gui_basics PUBLIC juce::juce_recommended_config_flags)

add_executable(uh20_cli tools/uh20_cli.cpp)
# the reference engine: the same source built with UH20_REFERENCE=1 (8x oversampling and every original numerical path); it
# renders tests/reference (tools/reference_check.py), which every faster engine is held to
add_executable(uh20_cli_ref tools/uh20_cli.cpp)
target_compile_definitions(uh20_cli_ref PRIVATE UH20_REFERENCE=1)
add_executable(uh20_bench tools/uh20_bench.cpp)
add_executable(uh20_bench_ref tools/uh20_bench.cpp)
target_compile_definitions(uh20_bench_ref PRIVATE UH20_REFERENCE=1)
# the convergence build (amp-sanity's cli_32x): the shipping engine at 32x
add_executable(uh20_cli_ref32 tools/uh20_cli.cpp)
target_compile_definitions(uh20_cli_ref32 PRIVATE UH20_OS=32)
# the engine with its oversampling fixed at 1, for amp-sanity's spice_null (circuit against circuit at 384 kHz, no converters)
add_executable(uh20_cli_os1 tools/uh20_cli.cpp)
target_compile_definitions(uh20_cli_os1 PRIVATE UH20_OS=1)
# test only: the shipped engine with its slow states held, for amp-sanity's onset_duck (no other target contains it)
add_executable(uh20_freeze tools/uh20_freeze.cpp)
add_executable(uh20_prof tools/uh20_prof.cpp)
target_compile_definitions(uh20_prof PRIVATE UH20_PROFILE=1)

# tests: tests/uh20_tests.cpp (run with ctest, or uh20_tests --update to rewrite the goldens on purpose)
enable_testing()
add_executable(uh20_tests tests/uh20_tests.cpp)
add_test(NAME uh20_tests COMMAND uh20_tests)
# the same tests on the reference engine (UH20_REFERENCE=1): it stays buildable, and still renders the frozen goldens exactly
add_executable(uh20_tests_reference tests/uh20_tests.cpp)
target_compile_definitions(uh20_tests_reference PRIVATE UH20_REFERENCE=1)
add_test(NAME uh20_tests_reference COMMAND uh20_tests_reference)
if(MSVC)
    target_link_options(uh20_tests PRIVATE /STACK:8388608)
    target_link_options(uh20_tests_reference PRIVATE /STACK:8388608)
endif()
# (2026-12-14) the CLI refuses a knob argument it cannot fully parse, and echoes what it applied
add_test(NAME uh20_cli_args COMMAND bash ${CMAKE_SOURCE_DIR}/tools/test_cli_args.sh $<TARGET_FILE:uh20_cli>)
