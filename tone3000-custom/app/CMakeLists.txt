# tone3000-custom: live guitar chain (gate -> pedals -> NAM amp -> IR cab -> pedals -> EQ).
#
#   cmake -S app -B app/build -G "Visual Studio 17 2022" -A x64
#   cmake --build app/build --config Release
#
# Fetched code lives in ../third_party (see ../deps.md).
cmake_minimum_required(VERSION 3.22)
project(Tone3000Custom VERSION 0.1.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(T3K_BUILD_APP "Build the JUCE app (needs JUCE + the ASIO SDK)" ON)

set(T3K_THIRD_PARTY "${CMAKE_CURRENT_SOURCE_DIR}/../third_party" CACHE PATH "Fetched third-party code")
set(NAM_ROOT "${T3K_THIRD_PARTY}/t3k-api/native/deps/NeuralAmpModelerCore")
set(NAM_DEPS "${NAM_ROOT}/Dependencies")
set(ADT_ROOT "${NAM_DEPS}/AudioDSPTools")

if(NOT EXISTS "${NAM_ROOT}/NAM/dsp.h")
  message(FATAL_ERROR "NeuralAmpModelerCore is missing. See ../deps.md to fetch third_party.")
endif()

# ------------------------------------------------------------------------------
# DSP engine (no JUCE): NAM core + AudioDSPTools IR + our chain.
# OBJECT library on purpose: NAM registers architectures with static initialisers that a
# static archive would drop.
# ------------------------------------------------------------------------------
file(GLOB NAM_SOURCES "${NAM_ROOT}/NAM/*.cpp" "${NAM_ROOT}/NAM/*/*.cpp")
set(ADT_SOURCES
  "${ADT_ROOT}/dsp/dsp.cpp"
  "${ADT_ROOT}/dsp/wav.cpp"
  "${ADT_ROOT}/dsp/ImpulseResponse.cpp"
)

add_library(t3k_engine OBJECT
  src/engine/NamSlot.cpp
  src/engine/CabIr.cpp
  src/engine/Chain.cpp
  ${NAM_SOURCES}
  ${ADT_SOURCES}
)
target_include_directories(t3k_engine
  PUBLIC src "${NAM_ROOT}" "${ADT_ROOT}"
  SYSTEM PUBLIC "${NAM_DEPS}/eigen" "${NAM_DEPS}/nlohmann"
)
target_compile_definitions(t3k_engine PUBLIC NAM_ENABLE_A2_FAST EIGEN_NO_DEBUG EIGEN_DONT_PARALLELIZE)
if(MSVC)
  target_compile_options(t3k_engine PUBLIC /EHsc /bigobj)
  target_compile_definitions(t3k_engine PUBLIC NOMINMAX _USE_MATH_DEFINES)
endif()

# Offline test: worst-case CPU with all six NAM slots busy.
add_executable(chain_test tools/chain_test.cpp)
target_link_libraries(chain_test PRIVATE t3k_engine)

# ------------------------------------------------------------------------------
# JUCE app
# ------------------------------------------------------------------------------
if(T3K_BUILD_APP)
  include(FetchContent)
  FetchContent_Declare(JUCE
    GIT_REPOSITORY https://github.com/juce-framework/JUCE.git
    GIT_TAG        9.0.3
    GIT_SHALLOW    TRUE
  )
  FetchContent_MakeAvailable(JUCE)

  set(T3K_ASIO_SDK "${T3K_THIRD_PARTY}/asiosdk/ASIOSDK" CACHE PATH "Steinberg ASIO SDK (GPLv3 option)")
  if(NOT EXISTS "${T3K_ASIO_SDK}/common/iasiodrv.h")
    message(FATAL_ERROR "ASIO SDK not found at ${T3K_ASIO_SDK}. See ../deps.md.")
  endif()

  juce_add_gui_app(Tone3000Custom
    PRODUCT_NAME "tone3000-custom"
    COMPANY_NAME "personal"
    VERSION      "${PROJECT_VERSION}"
  )
  juce_generate_juce_header(Tone3000Custom)

  target_sources(Tone3000Custom PRIVATE
    src/Main.cpp
    src/MainComponent.cpp
    src/Session.cpp
    src/PedalView.cpp
    src/PedalboardComponent.cpp
    src/PresetRail.cpp
    src/SelectToneComponent.cpp
    src/SelfTest.cpp
    src/KnobAudit.cpp
    # TONE3000 client, vendored from tone-3000/api (MIT, see src/t3k/LICENSE-tone3000-api.txt)
    src/t3k/Types.cpp
    src/t3k/Http.cpp
    src/t3k/OAuth.cpp
    src/t3k/SecureStore.cpp
    src/t3k/Client.cpp
    src/t3k/ImageLoader.cpp
    src/t3k/LoopbackServer.cpp
    src/t3k/AuthFlow.cpp
    src/t3k/T3KConfig.cpp
  )
  target_include_directories(Tone3000Custom PRIVATE src src/t3k "${T3K_ASIO_SDK}/common")
  target_compile_definitions(Tone3000Custom PRIVATE
    JUCE_ASIO=1
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    DONT_SET_USING_JUCE_NAMESPACE=1
    T3K_EMBEDDED_WEBVIEW=0
    JUCE_APPLICATION_NAME_STRING="$<TARGET_PROPERTY:Tone3000Custom,JUCE_PRODUCT_NAME>"
    JUCE_APPLICATION_VERSION_STRING="$<TARGET_PROPERTY:Tone3000Custom,JUCE_VERSION>"
  )
  target_link_libraries(Tone3000Custom PRIVATE
    t3k_engine
    juce::juce_audio_utils
    juce::juce_gui_basics
    juce::juce_cryptography
    juce::juce_recommended_config_flags
  )
  if(WIN32)
    # DPAPI token storage (src/t3k/SecureStore.cpp)
    target_link_libraries(Tone3000Custom PRIVATE crypt32)
    target_compile_definitions(Tone3000Custom PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN)
  endif()
endif()
