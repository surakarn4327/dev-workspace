cmake_minimum_required(VERSION 3.22)
project(t3k_bench CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# third_party/t3k-api is fetched code (see third_party/README.md)
set(T3K_API_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../../third_party/t3k-api" CACHE PATH "tone-3000/api checkout")
add_subdirectory("${T3K_API_DIR}/native/preview-engine" preview_engine)

add_executable(t3k_bench bench.cpp)
target_link_libraries(t3k_bench PRIVATE preview_engine)
