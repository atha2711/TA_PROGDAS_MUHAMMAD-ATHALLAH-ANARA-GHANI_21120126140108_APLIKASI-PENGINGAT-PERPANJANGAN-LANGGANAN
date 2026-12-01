"""
RenewAlert
Aplikasi Pengingat Perpanjangan Langganan dan Rekap Biaya Layanan Digital

Modul yang digunakan (tanpa OOP):
1. Variabel, tipe data, dan list  -> data langganan disimpan di list berisi dictionary
2. Pengkondisian                  -> validasi input dan penentuan status jatuh tempo
3. Perulangan                     -> menghitung total, menampilkan daftar, menghitung estimasi
4. Function                       -> seluruh logika dipisah menjadi fungsi-fungsi kecil
5. Stack dan Queue                -> Stack untuk undo hapus, Queue untuk antrean jatuh tempo
6. GUI (Tkinter)                  -> form input, tabel daftar, dan panel rekap
"""

import calendar
import json
import os
import tkinter as tk
from collections import deque
from datetime import date, datetime, timedelta
from tkinter import messagebox, ttk


# =====================================================================
# MODUL 1: VARIABEL, TIPE DATA, DAN LIST
# =====================================================================
FILE_DATA = "data_langganan.json" # File untuk menyimpan data langganan
FORMAT_TANGGAL = "%d-%m-%Y" # Format tanggal yang digunakan di aplikasi (dd-mm-yyyy)
DAFTAR_KATEGORI = ["Hiburan", "Belajar", "Cloud", "Produktivitas", "Lainnya"] # Kategori langganan yang tersedia
DAFTAR_SIKLUS = ["Mingguan", "Bulanan", "Tahunan"] # Siklus langganan yang tersedia
BATAS_PENGINGAT = 3  # pengingat muncul jika jatuh tempo <= 3 hari

# Setiap langganan adalah dictionary:
# {"nama": str, "kategori": str, "harga": int, "tanggal": "dd-mm-yyyy", "siklus": str}
daftar_langganan = []

# Stack: menyimpan hasil hapus (LIFO) untuk fitur undo.
# Satu isi stack = satu aksi hapus (list), jadi hapus banyak sekaligus bisa di-undo sekaligus.
stack_hapus = []

# Urutan baris yang sedang tampil di tabel (sudah terurut dari antrean)
urutan_tampil = []

# Menyimpan widget GUI agar mudah diakses antar fungsi
w = {}


# =====================================================================
# MODUL 4: FUNCTION (fungsi bantu tanggal dan format)
# =====================================================================
def format_rupiah(angka): #ngubah angka biasa menjadi format rupiah
    "Mengubah angka menjadi format Rupiah, contoh: 54000 -> Rp54.000"
    return "Rp" + f"{angka:,.0f}".replace(",", ".") 


def baca_tanggal(teks): #code apabila terjadi salah input maka akan muncul error
    """Mengubah teks dd-mm-yyyy menjadi objek date. Mengembalikan None jika tidak valid."""
    try:
        return datetime.strptime(teks.strip(), FORMAT_TANGGAL).date()
    except ValueError:
        return None


def tulis_tanggal(tgl): #ngubah teks jadi bentuk dd-mm-yyyy
    """Mengubah objek date menjadi teks dd-mm-yyyy."""
    return tgl.strftime(FORMAT_TANGGAL)


def tanggal_berikutnya(tgl, siklus):
    """Menghitung tanggal perpanjangan berikutnya berdasarkan siklus."""
    if siklus == "Mingguan":
        return tgl + timedelta(days=7)

    if siklus == "Bulanan":
        bulan = tgl.month + 1
        tahun = tgl.year
        if bulan > 12:
            bulan = 1
            tahun += 1
    else:  # Tahunan
        bulan = tgl.month
        tahun = tgl.year + 1

    # Jika tanggal tidak ada di bulan tujuan (misal 31 Februari), pakai hari terakhir bulan itu
    hari_terakhir = calendar.monthrange(tahun, bulan)[1]
    hari = min(tgl.day, hari_terakhir)
    return date(tahun, bulan, hari)


def sisa_hari(tgl):
    """Jumlah hari dari hari ini sampai tanggal jatuh tempo (negatif jika sudah lewat)."""
    return (tgl - date.today()).days


def keterangan_sisa(sisa):
    """Teks status jatuh tempo berdasarkan sisa hari."""
    if sisa < 0:
        return f"Terlambat {abs(sisa)} hari"
    elif sisa == 0:
        return "Hari ini"
    elif sisa == 1:
        return "Besok"
    else:
        return f"{sisa} hari lagi"


def kunci_tanggal(langganan):
    """Kunci pengurutan: tanggal jatuh tempo."""
    return baca_tanggal(langganan["tanggal"])


# =====================================================================
# MODUL 4 + 3: FUNCTION DAN PERULANGAN (perhitungan biaya)
# =====================================================================
def biaya_per_bulan(langganan):
    """Mengonversi harga langganan menjadi biaya rata-rata per bulan."""
    harga = langganan["harga"]
    siklus = langganan["siklus"]

    if siklus == "Mingguan":
        return harga * 52 / 12 #52 minggu dalam setahun, dibagi 12 bulan
    elif siklus == "Bulanan":
        return harga
    else:  # Tahunan
        return harga / 12


def hitung_total_bulanan():
    """Total biaya semua langganan per bulan."""
    total = 0
    for langganan in daftar_langganan:
        total += biaya_per_bulan(langganan)
    return total


def hitung_total_tahunan():
    """Total biaya semua langganan per tahun."""
    return hitung_total_bulanan() * 12


def rekap_per_kategori():
    """Mengelompokkan biaya per bulan berdasarkan kategori. Hasil: dict {kategori: biaya}."""
    hasil = {}
    for langganan in daftar_langganan:
        kategori = langganan["kategori"]
        if kategori in hasil:
            hasil[kategori] += biaya_per_bulan(langganan)
        else:
            hasil[kategori] = biaya_per_bulan(langganan)
    return hasil


def estimasi_biaya_ke_depan(jumlah_hari=30):
    """
    Estimasi total tagihan yang akan jatuh tempo dalam jumlah_hari ke depan.
    Tagihan yang sudah terlambat dihitung satu kali sebagai tagihan yang harus segera dibayar.
    """
    hari_ini = date.today()
    batas = hari_ini + timedelta(days=jumlah_hari) #tanggal batas est (hari ini + 30 hari)
    total = 0

    for langganan in daftar_langganan:
        tgl = baca_tanggal(langganan["tanggal"])

        # Tagihan terlambat dihitung sekali, lalu lompat ke siklus berikutnya
        if tgl < hari_ini:
            total += langganan["harga"]
            while tgl < hari_ini:
                tgl = tanggal_berikutnya(tgl, langganan["siklus"])

        # Hitung tagihan yang jatuh tempo sampai batas (langganan mingguan bisa muncul beberapa kali)
        while tgl <= batas:
            total += langganan["harga"]
            tgl = tanggal_berikutnya(tgl, langganan["siklus"])

    return total


# =====================================================================
# MODUL 5: STACK DAN QUEUE
# =====================================================================
def buat_antrean_jatuh_tempo():
    """
    QUEUE: langganan diurutkan dari jatuh tempo terdekat lalu dimasukkan ke antrean (FIFO).
    Yang paling dekat jatuh tempo berada di depan antrean.
    """
    terurut = sorted(daftar_langganan, key=kunci_tanggal)
    antrean = deque()
    for langganan in terurut:
        antrean.append(langganan)  # enqueue
    return antrean


def ambil_pengingat():
    """
    Mengambil langganan yang jatuh tempo <= BATAS_PENGINGAT hari dengan cara dequeue.
    Karena antrean sudah terurut, proses berhenti saat ketemu tagihan yang masih lama.
    """
    antrean = buat_antrean_jatuh_tempo()
    hasil = []

    while len(antrean) > 0:
        langganan = antrean.popleft()  # dequeue
        sisa = sisa_hari(baca_tanggal(langganan["tanggal"]))
        if sisa <= BATAS_PENGINGAT:
            hasil.append((langganan, sisa))
        else:
            break

    return hasil


def hapus_langganan(daftar_dipilih):
    """STACK: langganan yang dipilih dihapus dari daftar, lalu di-push ke stack_hapus sebagai satu batch."""
    batch = []
    for langganan in daftar_dipilih:
        daftar_langganan.remove(langganan)
        batch.append(langganan)
    stack_hapus.append(batch)  # push
    simpan_data()


def undo_hapus():
    """STACK: mengembalikan batch hapus terakhir (pop). Mengembalikan None jika stack kosong."""
    if len(stack_hapus) == 0:
        return None
    batch = stack_hapus.pop()  # pop
    for langganan in batch:
        daftar_langganan.append(langganan)
    simpan_data()
    return batch


# =====================================================================
# MODUL 2: PENGKONDISIAN (validasi dan perubahan data)
# =====================================================================
def tambah_langganan(nama, kategori, harga_teks, tanggal_teks, siklus):
    """
    Menambah langganan baru. Mengembalikan teks pesan error jika input tidak valid,
    atau None jika berhasil.
    """
    nama = nama.strip()
    harga_bersih = harga_teks.replace(".", "").replace(",", "").strip()
    tgl = baca_tanggal(tanggal_teks)

    if nama == "":
        return "Nama langganan tidak boleh kosong."
    if kategori not in DAFTAR_KATEGORI:
        return "Pilih kategori terlebih dahulu."
    if not harga_bersih.isdigit() or int(harga_bersih) <= 0:
        return "Harga harus berupa angka lebih dari 0."
    if tgl is None:
        return "Tanggal harus berformat HH-BB-TTTT, contoh 05-12-2026."
    if siklus not in DAFTAR_SIKLUS:
        return "Pilih siklus tagihan terlebih dahulu."

    daftar_langganan.append({
        "nama": nama,
        "kategori": kategori,
        "harga": int(harga_bersih),
        "tanggal": tulis_tanggal(tgl),
        "siklus": siklus,
    })
    simpan_data()
    return None


def tandai_dibayar(langganan):
    """Memajukan jatuh tempo ke siklus berikutnya (dipanggil saat tagihan sudah dibayar)."""
    tgl = tanggal_berikutnya(baca_tanggal(langganan["tanggal"]), langganan["siklus"])
    while tgl < date.today():
        tgl = tanggal_berikutnya(tgl, langganan["siklus"])
    langganan["tanggal"] = tulis_tanggal(tgl)
    simpan_data()


def buat_data_contoh():
    """Mengisi beberapa data contoh dengan tanggal relatif terhadap hari ini (untuk demo)."""
    hari_ini = date.today()
    contoh = [
        ("Spotify", "Hiburan", 54990, 2, "Bulanan"),
        ("Netflix", "Hiburan", 54000, 6, "Bulanan"),
        ("Google One", "Cloud", 29000, 12, "Bulanan"),
        ("Canva Pro", "Produktivitas", 549000, 90, "Tahunan"),
        ("Duolingo Plus", "Belajar", 69000, -1, "Bulanan"),
    ]
    for nama, kategori, harga, selisih, siklus in contoh:
        tgl = hari_ini + timedelta(days=selisih)
        daftar_langganan.append({
            "nama": nama,
            "kategori": kategori,
            "harga": harga,
            "tanggal": tulis_tanggal(tgl),
            "siklus": siklus,
        })
    simpan_data()


# =====================================================================
# PENYIMPANAN DATA (JSON)
# =====================================================================
def simpan_data():
    """Menyimpan daftar langganan ke file JSON."""
    try:
        with open(FILE_DATA, "w", encoding="utf-8") as berkas:
            json.dump(daftar_langganan, berkas, indent=2, ensure_ascii=False)
    except OSError:
        pass


def muat_data():
    """Membaca daftar langganan dari file JSON jika ada."""
    if not os.path.exists(FILE_DATA):
        return
    try:
        with open(FILE_DATA, "r", encoding="utf-8") as berkas:
            data = json.load(berkas)
        for langganan in data:
            daftar_langganan.append(langganan)
    except (OSError, ValueError):
        pass


# =====================================================================
# MODUL 6: GUI (TKINTER)
# =====================================================================
def segarkan_tampilan():
    """Mengisi ulang tabel dan panel rekap dari data terbaru."""
    tabel = w["tabel"]
    for baris in tabel.get_children():
        tabel.delete(baris)

    # Tabel ditampilkan berdasarkan urutan antrean jatuh tempo (Queue)
    antrean = buat_antrean_jatuh_tempo()
    urutan_tampil.clear()
    nomor = 1
    while len(antrean) > 0:
        langganan = antrean.popleft()
        urutan_tampil.append(langganan)

        sisa = sisa_hari(baca_tanggal(langganan["tanggal"]))
        if sisa < 0:
            warna = "terlambat"
        elif sisa <= BATAS_PENGINGAT:
            warna = "dekat"
        else:
            warna = "normal"

        tabel.insert("", "end", iid=str(nomor - 1), tags=(warna,), values=(
            nomor,
            langganan["nama"],
            langganan["kategori"],
            format_rupiah(langganan["harga"]),
            langganan["siklus"],
            langganan["tanggal"],
            keterangan_sisa(sisa),
        ))
        nomor += 1

    # Panel rekap
    w["lbl_bulan"].config(text=format_rupiah(hitung_total_bulanan()))
    w["lbl_tahun"].config(text=format_rupiah(hitung_total_tahunan()))
    w["lbl_estimasi"].config(text=format_rupiah(estimasi_biaya_ke_depan(30)))

    teks_kategori = ""
    for kategori, biaya in rekap_per_kategori().items():
        teks_kategori += f"{kategori}: {format_rupiah(biaya)}/bulan\n"
    if teks_kategori == "":
        teks_kategori = "Belum ada data."
    w["lbl_kategori"].config(text=teks_kategori.strip())

    w["lbl_undo"].config(text=f"Riwayat hapus (stack): {len(stack_hapus)}")


def ambil_pilihan():
    """Mengembalikan list langganan yang dipilih di tabel (bisa lebih dari satu). Kosong jika tidak ada."""
    hasil = []
    for iid in w["tabel"].selection():
        hasil.append(urutan_tampil[int(iid)])
    if len(hasil) == 0:
        messagebox.showinfo("Pilih Data", "Pilih langganan di tabel terlebih dahulu.")
    return hasil


def perluas_pilihan(arah):
    """
    Shift + panah: memperluas pilihan ke baris atas/bawah.
    arah = -1 (atas) atau 1 (bawah). Jika bergerak kembali ke baris yang sudah dipilih,
    pilihan menyusut satu baris.
    """
    tabel = w["tabel"]
    semua = tabel.get_children()
    if len(semua) == 0:
        return "break"

    fokus = tabel.focus()
    if fokus == "":
        fokus = semua[0]

    posisi = semua.index(fokus) + arah
    if posisi < 0 or posisi >= len(semua):
        return "break"

    baru = semua[posisi]
    terpilih = tabel.selection()

    if baru in terpilih and fokus in terpilih:
        tabel.selection_remove(fokus)  # menyusut
    else:
        tabel.selection_add(fokus)
        tabel.selection_add(baru)      # memperluas

    tabel.focus(baru)
    tabel.see(baru)
    return "break"


def pilih_semua(event=None):
    """Memilih semua baris di tabel (Ctrl+A)."""
    w["tabel"].selection_set(w["tabel"].get_children())
    return "break"


def aksi_tambah(event = None):
    pesan = tambah_langganan(
        w["entri_nama"].get(),
        w["combo_kategori"].get(),
        w["entri_harga"].get(),
        w["entri_tanggal"].get(),
        w["combo_siklus"].get(),
    )
    if pesan is not None:
        messagebox.showerror("Input Tidak Valid", pesan)
        return

    w["entri_nama"].delete(0, tk.END)
    w["entri_harga"].delete(0, tk.END)
    segarkan_tampilan()


def aksi_hapus(event=None):
    """Dipanggil oleh tombol Hapus maupun tombol keyboard Delete."""
    dipilih = ambil_pilihan()
    if len(dipilih) == 0:
        return
    if len(dipilih) == 1:
        pertanyaan = f"Hapus langganan {dipilih[0]['nama']}?"
    else:
        pertanyaan = f"Hapus {len(dipilih)} langganan yang dipilih?"
    if messagebox.askyesno("Hapus", pertanyaan):
        hapus_langganan(dipilih)
        segarkan_tampilan()


def aksi_undo():
    batch = undo_hapus()
    if batch is None:
        messagebox.showinfo("Undo", "Tidak ada langganan yang bisa dikembalikan.")
        return
    segarkan_tampilan()
    messagebox.showinfo("Undo", f"{len(batch)} langganan dikembalikan.")


def aksi_dibayar():
    dipilih = ambil_pilihan()
    for langganan in dipilih:
        tandai_dibayar(langganan)
    if len(dipilih) > 0:
        segarkan_tampilan()


def aksi_data_contoh():
    buat_data_contoh()
    segarkan_tampilan()


def tampilkan_pengingat(tampilkan_jika_kosong=True):
    """Menampilkan pop-up pengingat untuk tagihan yang dekat jatuh tempo."""
    pengingat = ambil_pengingat()

    if len(pengingat) == 0:
        if tampilkan_jika_kosong:
            messagebox.showinfo(
                "Pengingat",
                f"Tidak ada tagihan yang jatuh tempo dalam {BATAS_PENGINGAT} hari ke depan.",
            )
        return

    baris = []
    for langganan, sisa in pengingat:
        baris.append(
            f"- {langganan['nama']} ({format_rupiah(langganan['harga'])}): {keterangan_sisa(sisa)}"
        )
    messagebox.showwarning("Pengingat Perpanjangan", "\n".join(baris))


def buat_gui():
    """Membangun seluruh tampilan aplikasi."""
    root = tk.Tk()
    root.title("RenewAlert - Pengingat Perpanjangan Langganan")
    root.geometry("980x680")
    root.minsize(900, 640)
    w["root"] = root

    gaya = ttk.Style()
    gaya.theme_use("clam")
    gaya.configure("Treeview", rowheight=26, font=("Segoe UI", 10))
    gaya.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

    # ----- Judul -----
    ttk.Label(root, text="RenewAlert", font=("Segoe UI", 18, "bold")).pack(anchor="w", padx=16, pady=(12, 0))
    ttk.Label(
        root,
        text="Pantau langganan digital, jatuh tempo, dan total biaya dalam satu tempat.",
    ).pack(anchor="w", padx=16, pady=(0, 8))

    # ----- Form tambah langganan -----
    form = ttk.LabelFrame(root, text="Tambah Langganan")
    form.pack(fill="x", padx=16, pady=4)

    ttk.Label(form, text="Nama").grid(row=0, column=0, padx=6, pady=(6, 0), sticky="w")
    ttk.Label(form, text="Kategori").grid(row=0, column=1, padx=6, pady=(6, 0), sticky="w")
    ttk.Label(form, text="Harga (Rp)").grid(row=0, column=2, padx=6, pady=(6, 0), sticky="w")
    ttk.Label(form, text="Jatuh tempo (HH-BB-TTTT)").grid(row=0, column=3, padx=6, pady=(6, 0), sticky="w")
    ttk.Label(form, text="Siklus").grid(row=0, column=4, padx=6, pady=(6, 0), sticky="w")

    w["entri_nama"] = ttk.Entry(form, width=18)
    w["entri_nama"].grid(row=1, column=0, padx=6, pady=6)

    w["combo_kategori"] = ttk.Combobox(form, values=DAFTAR_KATEGORI, state="readonly", width=12)
    w["combo_kategori"].current(0)
    w["combo_kategori"].grid(row=1, column=1, padx=6, pady=6)

    w["entri_harga"] = ttk.Entry(form, width=12)
    w["entri_harga"].grid(row=1, column=2, padx=6, pady=6)

    w["entri_tanggal"] = ttk.Entry(form, width=14)
    w["entri_tanggal"].insert(0, tulis_tanggal(date.today()))
    w["entri_tanggal"].grid(row=1, column=3, padx=6, pady=6)

    w["combo_siklus"] = ttk.Combobox(form, values=DAFTAR_SIKLUS, state="readonly", width=10)
    w["combo_siklus"].current(1)
    w["combo_siklus"].grid(row=1, column=4, padx=6, pady=6)

    ttk.Button(form, text="Tambah", command=aksi_tambah).grid(row=1, column=5, padx=10, pady=6)
    for kotak in (w["entri_nama"], w["entri_harga"], w["entri_tanggal"]):
        kotak.bind("<Return>", aksi_tambah)

    # ----- Tabel daftar langganan -----
    bingkai_tabel = ttk.Frame(root)
    bingkai_tabel.pack(fill="both", expand=True, padx=16, pady=8)

    kolom = ("no", "nama", "kategori", "harga", "siklus", "tanggal", "sisa")
    tabel = ttk.Treeview(bingkai_tabel, columns=kolom, show="headings", selectmode="extended", height=8)
    judul = {
        "no": ("No", 40),
        "nama": ("Nama", 190),
        "kategori": ("Kategori", 120),
        "harga": ("Harga", 110),
        "siklus": ("Siklus", 90),
        "tanggal": ("Jatuh Tempo", 110),
        "sisa": ("Status", 130),
    }
    for nama_kolom in kolom:
        teks, lebar = judul[nama_kolom]
        tabel.heading(nama_kolom, text=teks)
        tabel.column(nama_kolom, width=lebar, anchor="w")

    tabel.tag_configure("terlambat", background="#f8d7da")
    tabel.tag_configure("dekat", background="#fff3cd")

    gulir = ttk.Scrollbar(bingkai_tabel, orient="vertical", command=tabel.yview)
    tabel.configure(yscrollcommand=gulir.set)
    tabel.pack(side="left", fill="both", expand=True)
    gulir.pack(side="right", fill="y")
    w["tabel"] = tabel

    # Shortcut keyboard: Shift + panah (bawaan Treeview) untuk memilih banyak baris,
    # Delete / Backspace untuk menghapus baris yang dipilih, Ctrl+A untuk memilih semua.
    tabel.bind("<Shift-Up>", lambda event: perluas_pilihan(-1))
    tabel.bind("<Shift-Down>", lambda event: perluas_pilihan(1))
    tabel.bind("<Delete>", aksi_hapus)
    tabel.bind("<BackSpace>", aksi_hapus)
    tabel.bind("<Control-a>", pilih_semua)
    tabel.bind("<Command-a>", pilih_semua)

    # ----- Tombol aksi -----
    bingkai_tombol = ttk.Frame(root)
    bingkai_tombol.pack(fill="x", padx=16)
    ttk.Button(bingkai_tombol, text="Tandai Dibayar", command=aksi_dibayar).pack(side="left", padx=(0, 6))
    ttk.Button(bingkai_tombol, text="Hapus", command=aksi_hapus).pack(side="left", padx=6)
    ttk.Button(bingkai_tombol, text="Undo Hapus", command=aksi_undo).pack(side="left", padx=6)
    ttk.Button(bingkai_tombol, text="Cek Pengingat", command=tampilkan_pengingat).pack(side="left", padx=6)
    ttk.Button(bingkai_tombol, text="Isi Data Contoh", command=aksi_data_contoh).pack(side="left", padx=6)
    w["lbl_undo"] = ttk.Label(bingkai_tombol, text="")
    w["lbl_undo"].pack(side="right")
    ttk.Label(
        root,
        text="Tips: Shift + panah atas/bawah untuk memilih banyak baris, Delete untuk menghapus, Ctrl+A untuk memilih semua.",
        foreground="#555555",
    ).pack(anchor="w", padx=16, pady=(6, 0))

    # ----- Panel rekap -----
    rekap = ttk.LabelFrame(root, text="Rekap Biaya")
    rekap.pack(fill="x", padx=16, pady=10)

    ttk.Label(rekap, text="Total per bulan").grid(row=0, column=0, padx=14, pady=(8, 0), sticky="w")
    ttk.Label(rekap, text="Total per tahun").grid(row=0, column=1, padx=14, pady=(8, 0), sticky="w")
    ttk.Label(rekap, text="Estimasi 30 hari ke depan").grid(row=0, column=2, padx=14, pady=(8, 0), sticky="w")
    ttk.Label(rekap, text="Per kategori").grid(row=0, column=3, padx=14, pady=(8, 0), sticky="w")

    w["lbl_bulan"] = ttk.Label(rekap, text="", font=("Segoe UI", 13, "bold"))
    w["lbl_bulan"].grid(row=1, column=0, padx=14, pady=(0, 8), sticky="nw")
    w["lbl_tahun"] = ttk.Label(rekap, text="", font=("Segoe UI", 13, "bold"))
    w["lbl_tahun"].grid(row=1, column=1, padx=14, pady=(0, 8), sticky="nw")
    w["lbl_estimasi"] = ttk.Label(rekap, text="", font=("Segoe UI", 13, "bold"))
    w["lbl_estimasi"].grid(row=1, column=2, padx=14, pady=(0, 8), sticky="nw")
    w["lbl_kategori"] = ttk.Label(rekap, text="", justify="left")
    w["lbl_kategori"].grid(row=1, column=3, padx=14, pady=(0, 8), sticky="nw")


def main():
    muat_data()
    buat_gui()
    segarkan_tampilan()
    # Pengingat otomatis saat aplikasi dibuka (hanya muncul jika ada tagihan dekat)
    w["root"].after(400, lambda: tampilkan_pengingat(False))
    w["root"].mainloop()


if __name__ == "__main__":
    main()