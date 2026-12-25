"""Fixed-vector proxy: dequantized X and the original floating checkpoint W,b.
This test deliberately excludes conversion error at the network input.
The reference Y used below is also the word-by-word scoreboard in tb.sv.
"""
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[2]
raw = root/'v2/vec'
goldens = root/'v4.3/vec/streams'

def data(path, dtype):
    words = np.array([int(x,16) for x in path.read_text().split()],dtype='<u4')
    return words.view(dtype)

for suite in ('worst','base'):
    src = raw/'real_speech/worst' if suite=='worst' else raw
    ratios = []
    for layer in range(12):
        prefix = f'layer{layer:02d}'
        with np.load(raw/'weights'/(prefix+'.npz'), allow_pickle=False) as z:
            w, b = z['w_float'].astype(np.float64), z['b_float'].astype(np.float64)
            # The files store W as row-major [K,N].
            assert np.array_equal(data(src/(prefix+'_w.hex'),'<i2').reshape(64,256), z['w'])
            assert np.array_equal(data(src/(prefix+'_b.hex'),'<i4'), z['b'])
            assert np.array_equal(np.clip(np.rint(w*65536),-32768,32767), z['w'])
            assert np.array_equal(np.clip(np.rint(b*2**27),-2**31,2**31-1), z['b'])
        x = data(src/(prefix+'_x.hex'),'<i2').reshape(99,64).astype(np.float64)/2048
        y = data(goldens/suite/(prefix+'_y.hex'),'<i2').reshape(99,256).astype(np.float64)/2048
        ref = x @ w + b
        ratio = np.sqrt(np.mean((ref-y)**2))/max(np.sqrt(np.mean(ref**2)),1e-8)
        print(f'FIXED_X suite={suite} layer={layer} nrmse_pct={ratio*100:.8f}')
        ratios.append(ratio)
    print(f'FIXED_X_MAX suite={suite} layer={np.argmax(ratios)} nrmse_pct={max(ratios)*100:.8f}')
    assert len(ratios)==12 and np.all(np.asarray(ratios)<=.03)
