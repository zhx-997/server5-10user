#include "Vstream_tb.h"
#include "verilated.h"
#include "verilated_saif_c.h"
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <stdexcept>

// Measure between actual start events. Include the firmware notification,
// the host acknowledgement and every clear before the following task.
int main(int argc, char** argv) {
    VerilatedContext context;
    context.commandArgs(argc, argv);
    context.traceEverOn(true);
    Vstream_tb top{&context};
    VerilatedSaifC trace;
    top.trace(&trace, 99);
    const char* output = std::getenv("FC1_SAIF");
    if (!output) throw std::runtime_error("missing output path");
    trace.open(output);
    if (!trace.isOpen()) throw std::runtime_error("SAIF output");
    uint64_t start = 0, elapsed = 0;
    unsigned starts = 0;
    bool was_active = false;
    while (!context.gotFinish()) {
        top.eval();
        bool new_start = top.activity && !was_active;
        if (new_start) {
            if (top.high_clock || starts >= 12) throw std::runtime_error("unexpected start");
            if (!starts++) start = context.time();
        }
        if (starts && (starts < 12 || new_start)) {
            elapsed = context.time() - start;
            trace.dump(elapsed);
        }
        was_active = top.activity;
        if (context.gotFinish()) break;
        if (!top.eventsPending()) throw std::runtime_error("no events");
        context.time(top.nextTimeSlot());
    }
    if (starts != 12 || !elapsed || elapsed % 6666666)
        throw std::runtime_error("incomplete interval");
    top.final();
    trace.close();
    std::printf("START_INTERVALS count=11 cycles=%llu femtoseconds=%llu\n",
                (unsigned long long)(elapsed/6666666), (unsigned long long)elapsed);
}
