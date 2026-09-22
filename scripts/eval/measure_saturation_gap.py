import glob, cv2, numpy as np
def sat_profile(paths, label, limit=14):
    sats, vals = [], []
    for p in paths[:limit]:
        cap = cv2.VideoCapture(p); ok, fr = cap.read(); cap.release()
        if not ok: continue
        hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV)
        s = hsv[:,:,1].astype(float); v = hsv[:,:,2].astype(float)
        chroma = s > 40                       # pixels carrying any colour at all
        sats.append(s[chroma].mean() if chroma.any() else 0)
        vals.append(float(chroma.mean()))
    if sats:
        print(f"{label:<34} clips {len(sats):>3}   mean sat of chromatic px {np.mean(sats):6.1f}/255   chromatic area {np.mean(vals):5.1%}")

sat_profile(sorted(glob.glob('outputs/bench500/vbvr-bench/*/*/*/ground_truth.mp4')), 'abstract VBVR ground truth')
sat_profile(sorted(glob.glob('outputs/design-previews-20260916/videos/*/video.mp4')), 'design previews (owner reference)')
sat_profile(sorted(glob.glob('outputs/pilot-real-20260921/videos/*/00000/video.mp4')), 'pilot-real natural renders')
sat_profile(sorted(glob.glob('outputs/selected-renders-20260921/downloads/*/00000/video.mp4')), 'selected-renders (rejected pass)')
