#include "Vstream_tb.h"
#include "verilated.h"
#include "verilated_saif_c.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>

// Concatenate the measured intervals. Include the complete last clock
// period, ending at the falling edge following the final SRAM response.
int main(int argc, char** argv) {
    VerilatedContext context;
    context.commandArgs(argc, argv);
    context.traceEverOn(true);
    Vstream_tb top{&context};
    VerilatedSaifC saif;
    top.trace(&saif, 99);
    const char* path = std::getenv("FC1_SAIF");
    if (!path) throw std::runtime_error("FC1_SAIF must name an output file");
    saif.open(path);
    if (!saif.isOpen()) throw std::runtime_error("SAIF open failed");
    bool recording = false;
    uint64_t start = 0, accumulated = 0, windows = 0, beats = 0;
    while (!context.gotFinish()) {
        top.eval();
        if (top.activity && !recording) {
            if (top.high_clock) throw std::runtime_error("unaligned window start");
            start = context.time();
            recording = true;
        }
        if (recording) {
            const auto elapsed = context.time() - start;
            if (!top.activity && !top.high_clock) {
                if (elapsed % 6666666 != 0) throw std::runtime_error("partial clock period");
                accumulated += elapsed;
                beats += elapsed / 6666666;
                ++windows;
                recording = false;
            } else {
                saif.dump(accumulated + elapsed);
            }
        }
        if (context.gotFinish()) break;
        if (!top.eventsPending()) throw std::runtime_error("no future events");
        context.time(top.nextTimeSlot());
    }
    if (recording || !windows || !beats) throw std::runtime_error("incomplete trace");
    saif.dump(accumulated);
    top.final();
    saif.close();
    std::printf("FC1_SAIF tasks=%llu cycles=%llu femtoseconds=%llu\n",
                (unsigned long long)windows, (unsigned long long)beats,
                (unsigned long long)accumulated);
}
