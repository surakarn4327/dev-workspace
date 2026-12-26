// Throwaway benchmark: how long does one audio block take through the real NAM engine?
// Usage: t3k_bench model.nam input.wav [ir.wav]
#include "preview_engine.h"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <vector>

int main(int argc, char** argv) {
  if (argc < 3) {
    std::printf("usage: t3k_bench model.nam input.wav [ir.wav]\n");
    return 2;
  }
  using clock = std::chrono::steady_clock;
  const double sr = 48000.0;
  pe_engine* e = pe_create(sr, 4096);

  auto t0 = clock::now();
  if (pe_load_model(e, argv[1]) != 0) {
    std::printf("model load failed: %s\n", pe_last_error(e));
    return 1;
  }
  double loadMs = std::chrono::duration<double, std::milli>(clock::now() - t0).count();
  std::printf("model load: %.0f ms\n", loadMs);
  if (pe_load_input(e, argv[2]) != 0) { std::printf("input load failed: %s\n", pe_last_error(e)); return 1; }
  if (argc > 3 && pe_load_ir(e, argv[3]) != 0) { std::printf("ir load failed: %s\n", pe_last_error(e)); return 1; }
  std::printf("ir: %s\n\n", argc > 3 ? "on" : "off");

  for (int block : {64, 128, 256}) {
    std::vector<float> out(block);
    std::vector<double> ms;
    const int total = static_cast<int>(sr * 20.0) / block;
    ms.reserve(total);
    pe_seek_start(e);
    pe_set_playing(e, 1);
    for (int i = 0; i < total + 200; ++i) {
      if (!pe_is_playing(e)) { pe_seek_start(e); pe_set_playing(e, 1); }
      auto a = clock::now();
      pe_process(e, out.data(), block);
      double d = std::chrono::duration<double, std::milli>(clock::now() - a).count();
      if (i >= 200) ms.push_back(d);  // skip warm-up
    }
    std::sort(ms.begin(), ms.end());
    double sum = 0;
    for (double v : ms) sum += v;
    const double avg = sum / ms.size();
    const double p99 = ms[static_cast<size_t>(ms.size() * 0.99)];
    const double deadline = block / sr * 1000.0;
    size_t over = 0;
    for (double v : ms) if (v > deadline) ++over;
    std::printf("block %3d (%.2f ms budget): avg %.3f ms  p99 %.3f ms  max %.3f ms  load %.1f%%  late blocks %zu/%zu\n",
                block, deadline, avg, p99, ms.back(), avg / deadline * 100.0, over, ms.size());
  }
  pe_destroy(e);
  return 0;
}
