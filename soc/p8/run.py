import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("e203", type=Path, help="e203_hbirdv2/rtl/e203")
parser.add_argument("--compile-only", action="store_true")
parser.add_argument("--iverilog", action="store_true")
parser.add_argument("--restore-vectors", action="store_true")
parser.add_argument("--samples", type=Path, help="Capture synchronous PPA input activity (Verilator)")
parser.add_argument("--packed-sram", action="store_true", help="Use the optional 28-bank public 45 nm mapping")
parser.add_argument("--gate-oracles", action="store_true", help="Also record output pins for mapped replay")
args = parser.parse_args()
if args.gate_oracles and not args.samples:
    parser.error("--gate-oracles requires --samples")
if args.samples:
    if args.iverilog:
        parser.error("--samples requires Verilator bind support")
    args.samples.mkdir(parents=True, exist_ok=True)
up = args.e203.resolve(strict=True)
p8 = Path(__file__).resolve().parent
p7 = p8.parent / 'p7'
v43 = p8.parents[1] / 'v4.3'
work = p8 / 'work'
work.mkdir(exist_ok=True)
build = Path(tempfile.mkdtemp(dir=work))
print('Build', build, flush=True)
# Check the P8.2 interfaces against the public memory model and
# the existing ICB stress tests before compiling the full E203.
for bench in ['tb_shared', 'tb_icb_elastic', 'tb_icb_turnover', 'tb_icb_forward']:
    if bench == 'tb_shared':
        units = [p8/'tb/tb_shared.sv', p8/'rtl/kwt_shared_sram.sv',
                 p8/'tb/kwt_banked_sram.sv']
    else:
        root = p7 if bench == 'tb_icb_turnover' else p8
        units = [root/'tb'/(bench+'.sv'), p8/'rtl/kwt43_icb_master.sv']
    subprocess.run(['iverilog', '-g2012', '-s', bench, '-o', bench, *units],
                   cwd=build, check=True, timeout=60)
    subprocess.run(['vvp', bench], cwd=build, check=True, timeout=60)
for src in [up/'core/config.v', up/'subsys/e203_subsys_main.v',
            p7/'rtl/e203_subsys_top.v', p7/'rtl/kwt_e203_soc_top.v',
            p7/'rtl/kwt43_core.sv', p7/'tb/tb_soc_boot.sv']:
    shutil.copyfile(src, build/src.name)
subprocess.run(['git', 'apply', '--no-index', '--whitespace=nowarn',
                str(p8/'integration.patch')], cwd=build, check=True)
sources = [build/'tb_soc_boot.sv', v43/'tb/kwt_sram_sim.sv', p8/'tb/kwt_banked_sram.sv']
sources += sorted((p8/'rtl').glob('*.sv')) + [build/'e203_subsys_main.v',
           build/'e203_subsys_top.v', build/'kwt_e203_soc_top.v']
for name in ['e203_ifu.v', 'e203_ifu_ift2icb.v', 'e203_lsu_ctrl.v', 'e203_itcm_ctrl.v',
             'kwt_itcm_sram_icb_ctrl.sv', 'sirv_sram_icb_ctrl.v',
             'e203_subsys_nice_core.v']:
    sources.append(p7/'rtl'/name)
if args.packed_sram:
    packed = p8.parents[1] / 'analysis/ppa/packed'
    sources.extend([packed/'sim.sv', packed/'banks.sv'])
for rel in (v43/'rtl.f').read_text().splitlines():
    name = Path(rel).name
    if args.packed_sram and name in ('kwt43_xram.sv', 'kwt43_wram.sv', 'kwt43_yram.sv'):
        continue
    if name in ['kwt43_writer.sv', 'kwt_rice_pack.sv', 'kwt43_icb_master.sv', 'kwt_mul16_pipe.sv']:
        continue
    sources.append(next(d/name for d in [build, p7/'rtl', v43/'rtl'] if (d/name).is_file()))
if args.samples:
    sources.append(p8/'tb/fc1_sample.sv')
    if args.gate_oracles:
        sources.append(p8.parents[1]/'analysis/ppa/replay/oracle.sv')
seen = {p.name for p in sources} | {'config.v'}
inc = [build, p8/'tb', p7/'tb', v43/'rtl']
for folder in ['core','general','subsys','perips','debug','mems','fab']:
    inc.extend(sorted({p.parent for p in (up/folder).rglob('*.v')}))
    sources.extend(p for p in sorted((up/folder).rglob('*.v')) if p.name not in seen)
flags = ['-I'+str(p) for p in inc] + ['-DDISABLE_SV_ASSERTION','-DKWT_STREAM_LOAD',
         "-DKWT_MEM_BASE=32'hA0000000", '-DKWT_MEM_BYTES=524288']
top = 'tb_soc_boot'
if args.iverilog:
    compile_cmd = ['iverilog','-g2012','-s',top,'-o','boot.vvp']
    run = ['vvp','-i','boot.vvp']
else:
    compile_cmd = ['verilator','--binary','--timing','-j','3','--top-module',top,
                   '-Wno-fatal','-Wno-WIDTH','-Wno-TIMESCALEMOD','-Wno-PINMISSING']
    run = ['./obj_dir/V'+top]
if args.iverilog:
    import os
    def relative(p):
        return Path(os.path.relpath(p, build)).as_posix()
    flags = ['-I'+relative(p) for p in inc] + flags[len(inc):]
    (build/'sources.f').write_text(''.join(relative(p)+'\n' for p in sources))
    files = ['-f','sources.f']
else:
    files = list(map(str,sources))
if args.restore_vectors:
    import sys
    vectors_job = subprocess.Popen([sys.executable, '-B', str(v43/'py/scalar_vectors.py')])
subprocess.run(compile_cmd + flags + files, cwd=build, check=True)
if args.restore_vectors and vectors_job.wait() != 0:
    raise RuntimeError("Frozen vector verification failed")
if not args.compile_only:
    for label in ['worst','base']:
        print('Testing',label,flush=True)
        vectors = v43/'vec/streams'/label
        for layer in range(12):
            if len((vectors/('layer%02d_y.hex'%layer)).read_text().splitlines())!=12672:
                raise ValueError('Incomplete raw Y')
        output = subprocess.run(run + ['+VEC_DIR='+vectors.as_posix(),
             '+FIRMWARE='+(p7/'firmware/firmware.hex').as_posix()], cwd=build,
             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=1200)
        print(output.stdout,flush=True)
        output.check_returncode()
        if 'SOC_EXECUTION_ALL_PASS tasks=12 checked_words=152064 boots=2' not in output.stdout:
            raise RuntimeError('Incomplete SoC regression')
        if args.samples:
            blocks = ['kwt_nice_core','kwt_system_ingress','kwt_shared_sram']
            if args.gate_oracles:
                blocks += [b+'_out' for b in blocks]
                blocks += ['kwt_system_ingress_warm','kwt_shared_sram_warm']
            for block in blocks:
                shutil.move(str(build/(block+'.samples')),
                            str(args.samples/(label+'-'+block+'.samples')))
