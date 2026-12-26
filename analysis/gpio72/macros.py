# Count the cells reachable in the synthesizable NICE hierarchy after flattening.
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
from collections import Counter

here = Path(__file__).resolve().parent
root = here.parents[1]
loader = root/'soc/gpio72'
p7, p8, v43 = root/'soc/p7/rtl', root/'soc/p8/rtl', root/'v4.3'
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    for name in ['kwt_e203_soc_top.v','kwt43_core.sv','kwt43_xram.sv','kwt43_wram.sv','kwt43_yram.sv']:
        shutil.copyfile(p7/name, work/name)
    shutil.copyfile(v43/'rtl/kwt_nice_core.sv', work/'kwt_nice_core.sv')
    subprocess.run(['git','apply','--no-index','--whitespace=nowarn',str(loader/'platform.patch')], cwd=work, check=True)
    rtl = [here/'cells.sv', loader/'dma.sv']
    for rel in (v43/'rtl.f').read_text().splitlines():
        name = Path(rel).name
        if name == 'kwt_rice_pack.sv':
            continue
        if name in ['kwt43_writer.sv', 'kwt43_icb_master.sv', 'kwt_mul16_pipe.sv']:
            rtl.append(p8/name)
        else:
            rtl.append(next(d/name for d in [work, p7, v43/'rtl'] if (d/name).is_file()))
    for p in rtl:
        if p.parent != work:
            shutil.copyfile(p, work/p.name)
    script = 'read_verilog -sv -DSYNTHESIS -DKWT_USE_FOUNDRY_SRAM ' + ' '.join(p.name for p in rtl) + """
chparam -set MEM_BASE 32'hA0000000 -set MEM_BYTES 524288 kwt_nice_core
hierarchy -check -top kwt_nice_core
proc
flatten
opt_clean
check -assert
select -assert-count 8 t:RAMSP1024X16
select -assert-count 64 t:RAMSP128X16
write_json cells.json
"""
    (work/'count.ys').write_text(script)
    subprocess.run(['yosys','-q','-s','count.ys'], cwd=work, check=True)
    modules = json.loads((work/'cells.json').read_text())['modules']
    print('Elaborated modules',list(modules))
    top, = [m for m in modules.values() if any(c['type']=='RAMSP1024X16' for c in m['cells'].values())]
    cells = top['cells']
    by_bank = Counter()
    for name, cell in cells.items():
        kind = cell['type']
        if kind.startswith('RAM'):
            bank = next(k for k in ('xbuffer','weights','outputs') if k in name)
            by_bank[bank,kind] += 1
    assert by_bank == {('xbuffer','RAMSP1024X16'):8,
                       ('weights','RAMSP128X16'):32,
                       ('outputs','RAMSP128X16'):32}, by_bank
    print('MACRO_PASS X=8x1024x16 W=32x128x16 Y=32x128x16 macros=72 bytes=32768')
