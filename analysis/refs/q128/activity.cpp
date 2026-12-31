#include "Vq128_probe.h"
#include "verilated.h"
#include "verilated_saif_c.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>

int main(int argc, char** argv) {
    VerilatedContext context;
    context.commandArgs(argc, argv);
    context.traceEverOn(true);
    Vq128_probe top{&context};
    VerilatedSaifC trace;
    top.trace(&trace, 99);
    const char* path = std::getenv("Q128_SAIF");
    if (!path) throw std::runtime_error("missing output name");
    trace.open(path);
    if (!trace.isOpen()) throw std::runtime_error("SAIF output");
    bool recording = false;
    uint64_t start = 0, total = 0;
    unsigned count = 0;
    while (!context.gotFinish()) {
        top.eval();
        if (top.activity && !recording) {
            if (top.high_clock || count == 12) throw std::runtime_error("unexpected Host edge");
            start = context.time();
            recording = true;
        }
        if (recording) {
            const auto elapsed = context.time()-start;
            if (top.activity) {
                // Consecutive windows share a timestamp when joined. Keep
                // the final rising edge and use the next representable fs
                // for the new low level. Elapsed time never accumulates a gap.
                trace.dump(total + elapsed + (count && !elapsed ? 1 : 0));
            } else {
                if (!top.high_clock || elapsed % 6666667 != 3333333)
                    throw std::runtime_error("missing final DMA response edge");
                std::printf("Q128_WINDOW id=%u fs=%llu\n", count, (unsigned long long)elapsed);
                total += elapsed;
                recording = false;
                trace.dump(total);
                ++count;
            }
        }
        if (context.gotFinish()) break;
        if (!top.eventsPending()) throw std::runtime_error("no simulation events");
        context.time(top.nextTimeSlot());
    }
    if (recording || count != 12) throw std::runtime_error("incomplete activity");
    top.final();
    trace.close();
    std::printf("Q128_SAIF tasks=%u fs=%llu\n", count, (unsigned long long)total);
}
