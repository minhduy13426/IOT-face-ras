import os, json, csv, hashlib
import cv2, numpy as np
import tensorflow as tf
from deepface import DeepFace

pkg_dir = os.path.dirname(os.path.abspath(__file__))
pre_dir = f'{pkg_dir}/_preproc'
int8_path = os.path.join(os.path.dirname(pkg_dir), 'FaceTrack_IOT_EDGE_COMPUTING', 'detect_and_crop', 'facenet512_int8.tflite')
int8_sha256 = hashlib.sha256(open(int8_path, 'rb').read()).hexdigest()

fp32_model = DeepFace.build_model('Facenet512')
itp = tf.lite.Interpreter(model_path=int8_path)
itp.allocate_tensors()
in_d, out_d = itp.get_input_details(), itp.get_output_details()

def standardize(img_bgr):
    img = cv2.resize(img_bgr, (160, 160))
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32)
    return np.expand_dims((img - img.mean()) / (img.std() + 1e-7), axis=0)

def cos_dist(a, b):
    a, b = np.array(a), np.array(b)
    return float(1.0 - np.dot(a, b) / (np.linalg.norm(a)*np.linalg.norm(b) + 1e-9))

def sweep_thresholds(pos, neg, write_csv_path=None):
    rows = []
    best_bal = {'bal_acc': -1}
    best_j = {'youden_j': -2}
    at_037 = None
    at_039 = None
    far_1 = None
    far_5 = None

    for th in np.round(np.arange(0.0, 1.001, 0.005), 3):
        tp = sum(1 for x in pos if x <= th)
        fn = len(pos) - tp
        fp = sum(1 for x in neg if x <= th)
        tn = len(neg) - fp
        tar = tp / len(pos)
        far = fp / len(neg)
        frr = fn / len(pos)
        acc = (tp + tn) / (len(pos) + len(neg))
        bal = 0.5 * (tar + (1 - far))
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        f1 = 2 * prec * tar / (prec + tar) if (prec + tar) > 0 else 0.0
        j = tar - far
        row = {
            'threshold': float(th),
            'accuracy_pct': round(acc*100, 2),
            'balanced_acc_pct': round(bal*100, 2),
            'tar_pct': round(tar*100, 2),
            'far_pct': round(far*100, 2),
            'frr_pct': round(frr*100, 2),
            'precision_pct': round(prec*100, 2),
            'f1_pct': round(f1*100, 2),
            'youden_j': round(j, 4),
            'tp': tp, 'fp': fp, 'tn': tn, 'fn': fn
        }
        rows.append(row)
        if row['balanced_acc_pct'] > best_bal['bal_acc']:
            best_bal = {'bal_acc': row['balanced_acc_pct'], **row}
        if row['youden_j'] > best_j['youden_j']:
            best_j = {**row}
        if abs(th - 0.37) < 1e-6: at_037 = row
        if abs(th - 0.39) < 1e-6: at_039 = row
        if far <= 0.01: far_1 = row
        if far <= 0.05: far_5 = row

    if write_csv_path:
        with open(write_csv_path, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    return {
        'best_balanced_acc': best_bal,
        'best_youden_j': best_j,
        'at_0_37': at_037,
        'at_0_39': at_039,
        'far_1_pct': far_1,
        'far_5_pct': far_5
    }

modes = ['A_Resize_Direct', 'B_Haar_Crop', 'C_Haar_Crop_Pad10', 'D_Haar_Align', 'E_Pi_Pipeline']
ablation_rows = []
summary = {'int8_model_sha256': int8_sha256, 'modes': {}}

for mode in modes:
    mdir = f'{pre_dir}/{mode}'
    v32_map, v8_map = {}, {}
    for fname in sorted(os.listdir(mdir)):
        if '__' not in fname: continue
        gid = fname.split('__')[0]
        img = cv2.imread(os.path.join(mdir, fname))
        if img is None: continue
        inp = standardize(img)
        v32_map.setdefault(gid, []).append(fp32_model.model.predict(inp, verbose=0)[0])
        itp.set_tensor(in_d[0]['index'], inp)
        itp.invoke()
        v8_map.setdefault(gid, []).append(itp.get_tensor(out_d[0]['index'])[0])

    gids = sorted(v32_map.keys())
    def build_pairs(vmap):
        pos, neg = [], []
        for i, g1 in enumerate(gids):
            vs = vmap[g1]
            for a in range(len(vs)):
                for b in range(a+1, len(vs)):
                    pos.append(cos_dist(vs[a], vs[b]))
            for j in range(i+1, len(gids)):
                g2 = gids[j]
                for v1 in vs:
                    for v2 in vmap[g2]:
                        neg.append(cos_dist(v1, v2))
        return pos, neg

    p32, n32 = build_pairs(v32_map)
    p8, n8 = build_pairs(v8_map)

    s32 = sweep_thresholds(p32, n32)
    s8 = sweep_thresholds(p8, n8, write_csv_path=(f'{pkg_dir}/threshold_sweep.csv' if mode == 'E_Pi_Pipeline' else None))

    if mode == 'E_Pi_Pipeline':
        open(f'{pkg_dir}/_e_pi_dists.json', 'w').write(json.dumps({'pos': p8, 'neg': n8}))

    summary['modes'][mode] = {'fp32': s32, 'int8': s8}
    for mname, s in [('FP32', s32), ('INT8', s8)]:
        b = s['best_balanced_acc']
        ablation_rows.append({
            'mode': mode, 'model': mname,
            'best_threshold': b['threshold'],
            'balanced_acc_pct': b['balanced_acc_pct'],
            'tar_pct': b['tar_pct'], 'far_pct': b['far_pct'],
            'f1_pct': b['f1_pct'], 'youden_j': b['youden_j']
        })

with open(f'{pkg_dir}/ablation_study.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(ablation_rows[0].keys()))
    w.writeheader()
    w.writerows(ablation_rows)

open(f'{pkg_dir}/benchmark_v4_validation.json', 'w', encoding='utf-8').write(json.dumps(summary, indent=2))
print('BENCHMARK_V4_DONE')

