"""Video motion untuk Adobe Stock/Gumroad. Digambar kode (tanpa kuota AI). Analisis dari data Anda."""
import csv, os, re, subprocess, sys
from pathlib import Path
import cv2
import numpy as np

W, H, FPS = 1920, 1080, 30
TAU = 2 * np.pi
F = cv2.FONT_HERSHEY_SIMPLEX
DATA = Path("riset/motion.csv")
KOLOM = ["efek", "kata_cari", "jumlah_hasil", "diterima", "unduhan", "dibuat"]


R = np.random.default_rng(7)
P = R.random((90, 5))


def gradient(top, bottom):
    t = np.linspace(0, 1, H)[:, None, None]
    return (np.array(top[::-1]) * (1 - t) + np.array(bottom[::-1]) * t).repeat(W, 1).astype(np.uint8)


def waves(t):  # garis gelombang di bagian bawah, ruang teks di atas
    img = gradient((8, 18, 38), (10, 42, 62))
    x = np.linspace(0, W, 240)
    for i in range(28):
        u = i / 27
        y = (650 + u * 300 + 75 * np.sin(x / W * TAU * 1.5 + TAU * t + u * 3)
             + 35 * np.sin(x / W * TAU * 3 - TAU * t + u * 7))
        color = (int(190 - 60 * u), int(200 - 130 * u), int(40 + 190 * u))  # BGR
        cv2.polylines(img, [np.stack([x, y], 1).astype(np.int32)], False, color, 2, cv2.LINE_AA)
    return img


def bokeh(t):  # lingkaran cahaya naik di sisi kanan, ruang teks di kiri
    base = gradient((52, 30, 24), (20, 12, 16)).astype(np.float32)
    glow = np.zeros((H // 4, W // 4, 3), np.float32)
    for a, b, c, d, e in P:
        y = ((b - t * (1 + int(e * 2))) % 1) * 1.3 - .15
        x = .45 + .55 * a + .02 * np.sin(TAU * (t + d))
        k = .35 + .65 * (.5 + .5 * np.sin(TAU * (2 * t + c)))
        cv2.circle(glow, (int(x * W / 4), int(y * H / 4)), int(4 + 20 * c ** 2),
                   (45 * k, 120 * k + 40 * d, 210 * k), -1, cv2.LINE_AA)
    glow = cv2.resize(cv2.GaussianBlur(glow, (0, 0), 3), (W, H))
    return np.clip(base + glow, 0, 255).astype(np.uint8)


def hexes(t):  # kisi segi enam berdenyut di pojok, ruang teks di kiri
    img = np.full((H, W, 3), (238, 241, 244), np.uint8)
    r = 52
    for col in range(27):
        for row in range(14):
            x = col * r * 1.5
            y = row * r * 1.732 + (col % 2) * r * .866
            near = np.clip((x / W - .38) * 1.7, 0, 1)
            if near <= 0:
                continue
            s = .5 + .5 * np.sin(TAU * t - (x + y) / 210)
            size = r * .9 * near * (.35 + .65 * s)
            ang = np.arange(6) * TAU / 6
            pts = np.stack([x + size * np.cos(ang), y + size * np.sin(ang)], 1).astype(np.int32)
            color = tuple(int(a * (1 - s) + b * s) for a, b in zip((196, 178, 152), (120, 130, 20)))
            cv2.fillConvexPoly(img, pts, color, cv2.LINE_AA)
    return img


bursts=[(12,26),(70,80),(118,140),(190,204)]  # awal dan akhir hitam: mudah di-loop
def glitch(n):
    img=np.zeros((H,W,3),np.uint8)
    if any(a<=n<b for a,b in bursts):
        r=np.random.default_rng(n//2)  # tiap pola ditahan 2 bingkai
        for _ in range(int(r.integers(8,28))):
            y=int(r.integers(0,H)); h=int(r.integers(2,46)); x=int(r.integers(-200,W)); w=int(r.integers(80,1100))
            color=[(255,255,0),(255,0,255),(0,40,255),(210,210,210)][int(r.integers(4))]
            k=float(r.uniform(.25,.75))
            cv2.rectangle(img,(x,y),(x+w,y+h),tuple(int(c*k) for c in color),-1)
        for _ in range(int(r.integers(20,60))):
            x,y=int(r.integers(W)),int(r.integers(H))
            cv2.rectangle(img,(x,y),(x+int(r.integers(8,60)),y+int(r.integers(4,18))),(160,160,160),-1)
        img[:,:,2]=np.roll(img[:,:,2],18,1); img[:,:,0]=np.roll(img[:,:,0],-18,1)  # pecah warna RGB
        img[::4]=(img[::4]*.35).astype(np.uint8)  # garis layar
    return img


def txt(im,s,p,scale,c,t=2): cv2.putText(im,s,p,F,scale,c,t,cv2.LINE_AA)
def window(im,x,y):
    cv2.rectangle(im,(x,y),(x+600,y+280),(240,240,240),-1)
    cv2.rectangle(im,(x,y),(x+600,y+55),(70,45,40),-1)
    txt(im,"SYSTEM ERROR",(x+20,y+38),.8,(255,255,255))
    txt(im,"X",(x+560,y+38),.8,(255,255,255))
    cv2.circle(im,(x+70,y+135),36,(45,45,215),-1,cv2.LINE_AA)
    txt(im,"!",(x+62,y+150),1.4,(255,255,255),4)
    txt(im,"Something went wrong.",(x+135,y+125),.9,(30,30,30))
    txt(im,"Code: 0x00F4A1",(x+135,y+170),.7,(90,90,90))
    cv2.rectangle(im,(x+420,y+210),(x+570,y+255),(150,90,30),-1)
    txt(im,"OK",(x+475,y+242),.8,(255,255,255))

R3=np.random.default_rng(3); POS=[(int(R3.integers(40,1280)),int(R3.integers(40,760))) for _ in range(30)]
def popups(n):  # latar hijau untuk chroma key
    im=np.full((H,W,3),(0,255,0),np.uint8)
    shown=min(len(POS),0 if n<15 else 1+int(((n-15)/30)**1.7*3)) if n<200 else 0
    for x,y in POS[:shown]: window(im,x,y)
    return im

LOG=["kernel: memory read failed at 0x7FFA21","disk: sector not responding","process 4412 terminated unexpectedly",
     "retrying connection ... failed","warning: temperature out of range","fatal: unable to mount volume"]
def crash(n):
    im=np.full((H,W,3),(18,10,8),np.uint8)
    for i in range(min(n//4,26)):
        s=LOG[(i*5+2)%len(LOG)]
        txt(im,f"[{i*0.137:07.3f}] {s}",(70,70+i*38),.8,(80,80,235) if "fatal" in s else (150,220,150))
    if n>120 and (n//15)%2==0:
        cv2.rectangle(im,(560,420),(1360,660),(35,25,190),-1)
        txt(im,"SYSTEM FAILURE",(650,540),2.2,(255,255,255),5)
        txt(im,"please restart device",(760,610),1.0,(230,230,230))
    if 100<n<125 or 185<n<215:
        r=np.random.default_rng(n//2)
        for _ in range(14):
            y=int(r.integers(0,H-60)); h=int(r.integers(8,60))
            im[y:y+h]=np.roll(im[y:y+h],int(r.integers(-160,160)),1)
        im[:,:,2]=np.roll(im[:,:,2],14,1)
    return im


loop = lambda f: (lambda n: f(n / 300))
# nama: (fungsi, detik, kata cari di Adobe, judul, keyword)
EFEK = {
    "wave-lines": (loop(waves), 10, "neon wave lines loop", "Flowing neon wave lines on dark blue background seamless loop",
        "wave, lines, abstract background, seamless loop, neon, technology, data flow, dark blue, digital, motion background, copy space, animation"),
    "hexagon-pulse": (loop(hexes), 10, "hexagon background loop", "Pulsing teal hexagon pattern on white background seamless loop",
        "hexagon, geometric, abstract background, seamless loop, teal, white background, pulse, corporate, technology, minimal, copy space, animation"),
    "bokeh": (loop(bokeh), 10, "bokeh particles loop", "Warm bokeh light particles rising on dark background seamless loop",
        "bokeh, particles, abstract background, seamless loop, warm light, golden, glow, festive, dark background, copy space, animation, defocused"),
    "glitch": (glitch, 8, "glitch overlay", "Digital glitch overlay effect with RGB distortion on black background",
        "glitch, overlay, distortion, digital noise, rgb split, error, transition, black background, vhs, signal interference, cyber, video effect"),
    "error-popups": (popups, 8, "error popup green screen", "Multiple computer error pop-up windows appearing on green screen",
        "computer error, pop up, warning window, system error, green screen, chroma key, cyber security, software crash, alert, overlay, animation"),
    "system-crash": (crash, 8, "system crash screen", "Computer system failure screen with error log and glitch effect",
        "system failure, system crash, computer error, terminal, error log, glitch, cyber attack concept, technology, warning, animation, software bug"),
}


def angka(s):
    return int(re.sub(r"\D", "", s or "") or 0)


def baca():
    rows = {}
    if DATA.exists():
        isi = DATA.read_text(encoding="utf-8-sig").splitlines()
        sep = ";" if ";" in isi[0] else ","
        rows = {r["efek"]: r for r in csv.DictReader(isi, delimiter=sep)}
    for nama, e in EFEK.items():
        rows.setdefault(nama, {"efek": nama, "kata_cari": e[2]})
    return rows


def simpan(rows):
    DATA.parent.mkdir(exist_ok=True)
    with DATA.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, KOLOM)
        w.writeheader()
        w.writerows(rows.values())


def urutan(rows):
    """Bukti nyata (unduhan) dulu, lalu diterima, lalu pesaing paling sedikit."""
    def skor(r):
        status = (r.get("diterima") or "").strip().lower()
        return (-angka(r.get("unduhan")), {"ya": 0, "": 1, "tidak": 2}.get(status, 1),
                angka(r.get("jumlah_hasil")) or 10**12)
    return sorted(rows.values(), key=skor)


def render(nama, out):
    make, detik = EFEK[nama][:2]
    path = Path(out, f"{nama}.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)
    for n in range(FPS * detik):
        ff.stdin.write(make(n).tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg gagal")


def main(aksi, pilihan, out="output/motion"):
    rows = baca()
    if aksi == "buat":
        Path(out).mkdir(parents=True, exist_ok=True)
        if pilihan == "terbaik":  # satu efek terbaik yang belum dibuat
            pilihan = next((r["efek"] for r in urutan(rows) if not r.get("dibuat")), None)
            if not pilihan:
                sys.exit("Semua efek sudah dibuat")
        render(pilihan, out)
        e = EFEK[pilihan]
        with Path(out, "metadata.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["Filename", "Title", "Keywords", "Category", "Releases"])
            w.writerow([f"{pilihan}.mp4", e[3], e[4], "", ""])
        rows[pilihan]["dibuat"] = "ya"
    for i, r in enumerate(urutan(rows), 1):
        print(i, r["efek"], "| pesaing:", r.get("jumlah_hasil") or "-", "| diterima:",
              r.get("diterima") or "-", "| unduhan:", r.get("unduhan") or "0")
    simpan(rows)


if __name__ == "__main__":
    main(os.getenv("AKSI", "analisis"), os.getenv("EFEK", "terbaik"))
