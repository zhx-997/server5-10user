import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument('e203',type=Path)
parser.add_argument('--upstream',action='store_true',help='Use upstream IFU, LSU and TCM controllers')
args=parser.parse_args()
up=args.e203.resolve(strict=True)
here=Path(__file__).resolve().parent
root=here.parents[1]
p7,p8,v43=root/'soc/p7',root/'soc/p8',root/'v4.3'
work=root/'build/gpio72'
work.mkdir(parents=True,exist_ok=True)
build=Path(tempfile.mkdtemp(dir=work))
def call(argv):
    subprocess.run(argv,cwd=build,check=True)
for name in ['kwt_e203_soc_top.v','kwt43_core.sv','kwt43_xram.sv','kwt43_wram.sv','kwt43_yram.sv']:
    shutil.copyfile(p7/'rtl'/name,build/name)
shutil.copyfile(up/'core/config.v',build/'config.v')
shutil.copyfile(v43/'rtl/kwt_nice_core.sv',build/'kwt_nice_core.sv')
call(['git','apply','--no-index','--whitespace=nowarn','--include=config.v',str(p8/'integration.patch')])
call(['git','apply','--no-index','--whitespace=nowarn',str(here/'platform.patch')])
top=(build/'kwt_e203_soc_top.v').read_text()
assert '.soc_hfclk(sys_clk)' in top and 'assign sys_clk' not in top
assert 'load_cmd' not in top and 'u_shared_arbiter' not in top and '.cmd_valid(sysmem_icb_cmd_valid)' in top
assert 'output_keys()' in (build/'kwt43_core.sv').read_text()
profiles=json.loads((v43/'py/profile42.json').read_text())['profiles']
assert [p['layer'] for p in profiles]==list(range(12))
(build/'shifts.inc').write_text(''.join(f'.word {x+16*w+256*y}\n' for x,w,y in [p['shifts'] for p in profiles]))
call(['riscv64-unknown-elf-gcc','-march=rv32imac_zicsr','-mabi=ilp32','-nostdlib','-nostartfiles',
      '-Wl,--no-relax','-T',str(p7/'firmware/link.ld'),str(here/'gpio.S'),'-o','gpio.elf'])
call(['riscv64-unknown-elf-objcopy','-O','binary','gpio.elf','gpio.bin'])
b=(build/'gpio.bin').read_bytes()
assert len(b)%4==0 and len(b)<16384
(work/'fw.hex').write_text(''.join('%08x\n'%int.from_bytes(b[i:i+4],'little') for i in range(0,len(b),4)))
sources=[here/'tb.sv',here/'dma.sv',v43/'tb/kwt_sram_sim.sv',p8/'tb/kwt_banked_sram.sv',
         build/'kwt_e203_soc_top.v',p7/'rtl/e203_subsys_top.v']
sources+=[p8/'rtl'/s for s in ['kwt_shared_sram.sv','kwt43_icb_master.sv','kwt43_writer.sv','kwt_mul16_pipe.sv']]
sources.append(p7/'rtl/e203_subsys_nice_core.v')
if not args.upstream:
    for name in ['e203_ifu.v','e203_ifu_ift2icb.v','e203_lsu_ctrl.v','e203_itcm_ctrl.v',
                 'kwt_itcm_sram_icb_ctrl.sv','sirv_sram_icb_ctrl.v']:
        sources.append(p7/'rtl'/name)
for rel in (v43/'rtl.f').read_text().splitlines():
    name = Path(rel).name
    if name in ['kwt43_writer.sv', 'kwt_rice_pack.sv', 'kwt43_icb_master.sv', 'kwt_mul16_pipe.sv']:
        continue
    sources.append(next(d/name for d in [build, p7/'rtl', v43/'rtl'] if (d/name).is_file()))
seen = {p.name for p in sources} | {'config.v'}
inc = [build, p8/'tb', p7/'tb', v43/'rtl']
for folder in ['core','general','subsys','perips','debug','mems','fab']:
    inc.extend(sorted({p.parent for p in (up/folder).rglob('*.v')}))
    sources.extend(p for p in sorted((up/folder).rglob('*.v')) if p.name not in seen)
if args.upstream:
    for name in ('e203_ifu.v','e203_ifu_ift2icb.v','e203_lsu_ctrl.v','e203_itcm_ctrl.v',
                 'sirv_sram_icb_ctrl.v','e203_subsys_main.v','e203_subsys_mems.v',
                 'e203_subsys_perips.v','apb_gpio.v'):
        chosen = [p for p in sources if p.name==name]
        assert len(chosen)==1 and up in chosen[0].parents, (name,chosen)
        print('UPSTREAM',chosen[0].relative_to(up))
    assert not any(p.name=='kwt_itcm_sram_icb_ctrl.sv' for p in sources)
flags = ['-I'+str(p) for p in inc] + ['-DDISABLE_SV_ASSERTION',
         "-DKWT_MEM_BASE=32'hA0000000", '-DKWT_MEM_BYTES=524288']

assert not any(x.name in ('kwt_system_ingress.sv','kwt_panel_release.sv') for x in sources)
call(['verilator','--binary','--timing','-j','3','--top-module','tb_gpio72',
      '-Wno-fatal','-Wno-WIDTH','-Wno-TIMESCALEMOD','-Wno-PINMISSING',
      *flags,*map(str,sources)])
shutil.copy2(build/'obj_dir/Vtb_gpio72',work/'sim')
print('GPIO72 BUILD',build)
