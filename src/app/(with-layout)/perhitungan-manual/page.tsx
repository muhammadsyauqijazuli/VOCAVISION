"use client";

import { useState } from "react";

type Row = string[];
const steps = [
  { title: "Sumber data & label", tag: "01 · Data" },
  { title: "Encoding & bootstrap", tag: "02 · Persiapan" },
  { title: "Gini awal tiap pohon", tag: "03 · Gini" },
  { title: "Bandingkan kandidat split", tag: "04 · Gain" },
  { title: "Telusuri pohon sampai daun", tag: "05 · Rekursi" },
  { title: "Ringkasan lima pohon", tag: "06 · Forest" },
  { title: "Voting satu sampel", tag: "07 · Prediksi" },
  { title: "Evaluasi & batas interpretasi", tag: "08 · Evaluasi" },
];

const roots: Row[] = [
  ["1", "6 / 5 / 4", "0,657778", "skor_skill_level ≤ 83,165", "0,296296", "0,361481"],
  ["2", "2 / 8 / 5", "0,586667", "skor_skill_level ≤ 86,5", "0,213333", "0,373333"],
  ["3", "5 / 6 / 4", "0,657778", "screen_time ≤ 6,5", "0,460606", "0,197172"],
  ["4", "6 / 4 / 5", "0,657778", "screen_time ≤ 9", "0,460606", "0,197172"],
  ["5", "4 / 5 / 6", "0,657778", "pendapatan < 2 juta ≤ 0,5", "0,553846", "0,103932"],
];
const bootstrap: Row[] = [
  ["1", "6 / 5 / 4", "10", "5", "5"],
  ["2", "2 / 8 / 5", "8", "7", "7"],
  ["3", "5 / 6 / 4", "10", "5", "5"],
  ["4", "6 / 4 / 5", "10", "5", "5"],
  ["5", "4 / 5 / 6", "11", "4", "4"],
];
const rootsCandidates: Row[] = [
  ["skor_skill_level", "83,165", "6 / 9", "0 / 0,493827", "0,296296", "0,361481"],
  ["libur_tanpa_keterangan", "97,550", "8 / 7", "0,500000 / 0,571429", "0,533333", "0,124444"],
  ["stress_level_Sedang", "0,500", "10 / 5", "0,660000 / 0,480000", "0,600000", "0,057778"],
  ["pendapatan < 2 juta", "0,500", "4 / 11", "0,500000 / 0,661157", "0,618182", "0,039596"],
];
const treeOne: Row[] = [
  ["ROOT", "15", "skor_skill_level ≤ 83,165", "6 / 9", "0,657778", "0,296296", "0,361481"],
  ["ROOT-N", "9", "study_environment_Kondusif ≤ 0,5", "7 / 2", "0,493827", "0,317460", "0,176367"],
  ["ROOT-N-K", "7", "screen_time ≤ 5,5", "3 / 4", "0,408163", "0,190476", "0,217687"],
];
const votes: Row[] = [
  ["Pohon 1", "Beresiko"], ["Pohon 2", "Beresiko"], ["Pohon 3", "Aman"], ["Pohon 4", "Beresiko"], ["Pohon 5", "Aman"],
];
const sampleVotes: Row[] = [
  ["1", "Beresiko", "Beresiko", "Beresiko", "Aman", "Beresiko", "Aman", "Beresiko", "Benar"],
  ["2", "Beresiko", "Beresiko", "Aman", "Aman", "Beresiko", "Beresiko", "Beresiko", "Benar"],
  ["3", "Beresiko", "Beresiko", "Beresiko", "Beresiko", "Beresiko", "Sangat Aman", "Beresiko", "Benar"],
  ["4", "Beresiko", "Beresiko", "Aman", "Beresiko", "Beresiko", "Aman", "Beresiko", "Benar"],
  ["5", "Beresiko", "Beresiko", "Beresiko", "Beresiko", "Aman", "Beresiko", "Beresiko", "Benar"],
  ["6", "Aman", "Sangat Aman", "Aman", "Aman", "Aman", "Aman", "Aman", "Benar"],
  ["7", "Aman", "Sangat Aman", "Aman", "Aman", "Aman", "Aman", "Aman", "Benar"],
  ["8", "Aman", "Aman", "Sangat Aman", "Aman", "Beresiko", "Aman", "Aman", "Benar"],
  ["9", "Aman", "Beresiko", "Aman", "Aman", "Aman", "Aman", "Aman", "Benar"],
  ["10", "Aman", "Aman", "Aman", "Aman", "Beresiko", "Aman", "Aman", "Benar"],
  ["11", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Aman", "Sangat Aman", "Benar"],
  ["12", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Benar"],
  ["13", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Beresiko", "Sangat Aman", "Benar"],
  ["14", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Benar"],
  ["15", "Sangat Aman", "Sangat Aman", "Aman", "Aman", "Sangat Aman", "Sangat Aman", "Sangat Aman", "Benar"],
];

function Card({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="rounded-xl border border-stroke bg-white p-4 dark:border-dark-3 dark:bg-dark-2"><h3 className="mb-2 font-semibold text-dark dark:text-white">{title}</h3><div className="text-sm leading-6 text-dark-5 dark:text-dark-6">{children}</div></section>;
}
function Formula({ children }: { children: React.ReactNode }) {
  return <div className="overflow-x-auto rounded-xl border border-stroke bg-gray-1 p-4 font-mono text-sm leading-7 text-dark dark:border-dark-3 dark:bg-[#111c2b] dark:text-white">{children}</div>;
}
function DataTable({ headers, rows }: { headers: string[]; rows: Row[] }) {
  return <div className="overflow-x-auto rounded-xl border border-stroke dark:border-dark-3"><table className="w-full text-left text-xs"><thead className="bg-gray-1 text-dark-5 dark:bg-[#111c2b] dark:text-dark-6"><tr>{headers.map((h) => <th key={h} className="whitespace-nowrap p-3 font-semibold">{h}</th>)}</tr></thead><tbody>{rows.map((row, i) => <tr key={i} className="border-t border-stroke text-dark dark:border-dark-3 dark:text-white">{row.map((cell, j) => <td key={j} className="min-w-20 p-3">{cell}</td>)}</tr>)}</tbody></table></div>;
}
function Metric({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl bg-gray-1 p-4 dark:bg-[#111c2b]"><p className="text-xs text-dark-5 dark:text-dark-6">{label}</p><p className="mt-1 text-lg font-bold text-dark dark:text-white">{value}</p></div>;
}

export default function ManualCalculationPage() {
  const [active, setActive] = useState(0);
  return <div className="mx-auto max-w-6xl space-y-6 pb-10">
    <header className="rounded-2xl bg-[#17153b] p-6 text-white md:p-8"><p className="text-xs font-semibold uppercase tracking-[0.18em] text-indigo-200">VOCAVISION · Bahan pemaparan</p><h1 className="mt-3 text-2xl font-bold md:text-3xl">Perhitungan Manual Random Forest 5 Pohon</h1><p className="mt-3 max-w-4xl text-sm leading-6 text-indigo-100">Pemaparan interaktif mengikuti notebook optimasi lokal: pembentukan label, sampel terstratifikasi 15 baris, bootstrap, Gini, Gini Split, Gini Gain, aturan pohon, dan majority voting.</p></header>
    <nav aria-label="Tahapan perhitungan" className="grid grid-cols-2 gap-2 md:grid-cols-4">{steps.map((s, i) => <button key={s.tag} type="button" onClick={() => setActive(i)} aria-current={active === i ? "step" : undefined} className={`rounded-xl border p-3 text-left ${active === i ? "border-primary bg-primary text-white" : "border-stroke bg-white text-dark dark:border-dark-3 dark:bg-dark-2 dark:text-white"}`}><span className="block text-[10px] font-semibold uppercase opacity-75">{s.tag}</span><span className="mt-1 block text-xs font-semibold">{s.title}</span></button>)}</nav>
    <main className="space-y-5 rounded-2xl border border-stroke bg-white p-5 dark:border-dark-3 dark:bg-dark-2 md:p-8"><div className="flex items-end justify-between border-b border-stroke pb-4 dark:border-dark-3"><div><p className="text-xs font-semibold uppercase tracking-widest text-primary">{steps[active].tag}</p><h2 className="mt-1 text-xl font-bold text-dark dark:text-white md:text-2xl">{steps[active].title}</h2></div><span className="text-sm text-dark-5 dark:text-dark-6">{active + 1} / {steps.length}</span></div>
      {active === 0 && <div className="space-y-5"><Card title="Pembentukan kelas target">Target dibuat dari nilai rata-rata rapor menggunakan ambang persentil dataset: P10 = 81,61 dan P80 = 85,66. Nilai ≤ P10 diberi kelas Beresiko; nilai di antara P10 dan P80 kelas Aman; nilai di atas P80 kelas Sangat Aman. Ikuti kondisi batas persis sesuai fungsi notebook saat mempresentasikan.</Card><div className="grid gap-3 md:grid-cols-3"><Metric label="Sampel manual" value="15 siswa"/><Metric label="Komposisi" value="5 per kelas"/><Metric label="Fitur setelah one-hot" value="20 fitur"/></div><Card title="Cara memilih sampel">Lima sampel dipilih untuk setiap kelas dari data_clean.csv dengan pengambilan acak terstratifikasi, seed 42. Kolom source_csv_line di notebook digunakan sebagai jejak asal baris. Ini sampel demonstrasi yang dibekukan untuk hitung manual, bukan pengganti evaluasi hold-out.</Card><Card title="Fitur numerik dan kategori">Atribut angka dipakai sebagai nilai numerik; atribut kategori seperti stress_level dan study_environment diubah menjadi indikator one-hot (contoh: study_environment_Kondusif bernilai 0 atau 1). Dengan 20 kolom fitur, banyak fitur kandidat per node adalah mtry = floor(√20) = 4.</Card></div>}
      {active === 1 && <div className="space-y-5"><Card title="Bootstrap dengan pengembalian">Setiap pohon mengambil 15 tarikan dari 15 sampel. Sampel yang sama dapat tertarik lebih dari sekali. Baris unik yang tidak tertarik menjadi out-of-bag (OOB). Distribusi kelas di bawah adalah jumlah tarikan bootstrap, jadi duplikasi ikut dihitung.</Card><DataTable headers={["Pohon", "Beresiko / Aman / Sangat Aman", "Bootstrap", "Baris unik", "Tarikan berulang", "OOB"]} rows={bootstrap}/><Formula>Bootstrap = 15 tarikan dengan pengembalian<br/>Baris unik + OOB = 15<br/>Contoh Pohon 1: 10 baris unik + 5 baris OOB = 15<br/>Jumlah tarikan berulang Pohon 1 = 15 − 10 = 5</Formula><Card title="Pemilihan fitur">Pada setiap node, empat fitur diambil acak dari 20 fitur (mtry = 4). Untuk setiap kandidat pada subset itu, threshold diuji; split dengan Gini Gain paling besar dipilih.</Card></div>}
      {active === 2 && <div className="space-y-5"><Card title="Rumus Gini Index">Gini(S) = 1 − Σ pᵢ², dengan pᵢ = jumlah kelas i / jumlah seluruh sampel pada node. Gini 0 menandakan node murni.</Card><Formula>Contoh akar Pohon 1: n = 15; Beresiko = 6, Aman = 5, Sangat Aman = 4<br/>Gini(root) = 1 − [(6/15)² + (5/15)² + (4/15)²]<br/>= 1 − [0,160000 + 0,111111 + 0,071111]<br/><strong>= 0,657778</strong></Formula><Card title="Distribusi dan Gini akar kelima pohon">Karena bootstrap berbeda, distribusi kelas dan Gini akar tiap pohon juga berbeda.</Card><DataTable headers={["Pohon", "Distribusi B / A / SA", "Gini akar"]} rows={roots.map(r => [r[0], r[1], r[2]])}/></div>}
      {active === 3 && <div className="space-y-5"><Card title="Bandingkan semua kandidat di akar Pohon 1">Gini Split = (n kiri/n) × Gini kiri + (n kanan/n) × Gini kanan. Gini Gain = Gini parent − Gini Split. Nilai gain tertinggi dipilih.</Card><DataTable headers={["Kandidat fitur", "Threshold", "n kiri / kanan", "Gini kiri / kanan", "Gini Split", "Gini Gain"]} rows={rootsCandidates}/><Formula>Contoh kandidat skor_skill_level ≤ 83,165:<br/>Gini Split = (6/15 × 0) + (9/15 × 0,493827) = 0,296296<br/>Gini Gain = 0,657778 − 0,296296 = 0,361481</Formula><Card title="Keputusan">Gain 0,361481 adalah yang terbesar di antara empat kandidat akar Pohon 1, maka fitur skor_skill_level dengan threshold 83,165 menjadi split akar. Cabang kiri berisi 6 data Beresiko (murni); cabang kanan memuat 5 Aman dan 4 Sangat Aman.</Card></div>}
      {active === 4 && <div className="space-y-5"><Card title="Ulangi perhitungan pada node yang belum murni">Node ROOT-N berisi 9 sampel dengan Gini 0,493827. Dipilih study_environment_Kondusif ≤ 0,5; Gini Split 0,317460 dan Gain 0,176367. Node lanjut ROOT-N-K berisi 7 sampel, dipilih screen_time ≤ 5,5; Gini Split 0,190476 dan Gain 0,217687.</Card><DataTable headers={["Node", "Jumlah data", "Split terpilih", "Kiri / kanan", "Gini node", "Gini Split", "Gain"]} rows={treeOne}/><Formula>ROOT: skor_skill_level ≤ 83,165<br/>└─ kanan → study_environment_Kondusif ≤ 0,5<br/>   └─ kanan → screen_time ≤ 5,5<br/><br/>Berhenti ketika mencapai kedalaman maksimum 3, node murni, atau syarat berhenti algoritma terpenuhi.</Formula><Card title="Makna notasi cabang">Notebook menamai cabang berdasarkan hasil split internal (K/N). Saat menjelaskan, sebutkan kondisi threshold dan distribusi kelasnya; jangan mengandalkan huruf cabang saja.</Card></div>}
      {active === 5 && <div className="space-y-5"><Card title="Split terbaik di root masing-masing pohon">Setiap pohon memperoleh bootstrap dan subset fitur berbeda. Tabel berikut meringkas fitur terpilih, impurity setelah split, dan penurunan impurity dari node akar.</Card><DataTable headers={["Pohon", "Distribusi kelas akar B/A/SA", "Gini akar", "Split akar terpilih", "Gini Split", "Gini Gain"]} rows={roots}/><Card title="Visualisasi struktur pohon dari notebook"><p className="mb-4">Setiap gambar berikut diambil langsung dari output notebook perhitungan manual. Angka N, Gini, Gain, threshold, dan label daun terlihat pada simpul pohon.</p><div className="space-y-5">{[1, 2, 3, 4, 5].map((tree) => <figure key={tree} className="overflow-hidden rounded-xl border border-stroke bg-white p-2 dark:border-dark-3"><figcaption className="px-2 py-2 text-sm font-semibold text-dark dark:text-white">Pohon {tree} · bootstrap 15 sampel</figcaption><img src={`/images/manual-rf-notebook/pohon-${tree}.png`} alt={`Diagram pohon keputusan Random Forest manual nomor ${tree} dari notebook`} className="h-auto w-full" /></figure>)}</div></Card><div className="grid gap-3 md:grid-cols-2"><Card title="Ukuran pohon manual">Pohon 1: 3 split / 4 daun. Pohon 2: 3 / 4. Pohon 3: 3 / 4. Pohon 4: 4 / 5. Pohon 5: 4 / 5.</Card><Card title="Aturan daun Pohon 1">skor_skill_level ≤ 83,165 → Beresiko (6/6).<br/>Pada cabang kanan, study_environment_Kondusif memisahkan kelompok; split screen_time berikutnya membedakan kelompok tersisa.</Card></div><Card title="Cara membacakan pohon">Telusuri satu baris siswa dari akar, uji kondisi, ikuti cabang sampai daun, lalu pilih kelas mayoritas daun sebagai suara pohon.</Card></div>}
      {active === 6 && <div className="space-y-5"><Card title="Contoh sampel nomor 1">Label aktual Beresiko. Telusuri karakteristik sampel melalui tiap aturan daun; lima pohon memberi suara seperti berikut.</Card><DataTable headers={["Pohon", "Suara"]} rows={votes}/><Formula>Suara Beresiko = 3<br/>Suara Aman = 2<br/>Suara Sangat Aman = 0<br/><strong>Mayoritas = Beresiko → prediksi benar</strong></Formula><Card title="Rekap 15 sampel manual"><DataTable headers={["No", "Aktual", "P1", "P2", "P3", "P4", "P5", "Mayoritas", "Hasil"]} rows={sampleVotes}/></Card></div>}
      {active === 7 && <div className="space-y-5"><div className="grid gap-3 md:grid-cols-3"><Metric label="Benar pada sampel manual" value="15 dari 15"/><Metric label="Akurasi majority voting" value="100%"/><Metric label="F1-macro pada sampel ini" value="1,00"/></div><Card title="Confusion matrix sampel manual (aktual × prediksi)"><DataTable headers={["Aktual \\ Prediksi", "Beresiko", "Aman", "Sangat Aman"]} rows={[["Beresiko", "5", "0", "0"], ["Aman", "0", "5", "0"], ["Sangat Aman", "0", "0", "5"]]}/></Card><Card title="Jangan menyamakan dua jenis hasil">Angka 100% berasal dari 15 sampel yang dipilih terstratifikasi untuk demonstrasi manual; notebook membandingkan hasil manual dan model final pada sampel tersebut. Itu bukan klaim performa generalisasi. Evaluasi hold-out model final 100 pohon pada notebook terpisah adalah akurasi 86,27% dan F1-macro 0,7528 pada 51 data uji. Laporkan metrik sesuai sumber dan prosedur evaluasinya.</Card><Card title="Narasi kesimpulan saat sidang">“Perhitungan manual memperlihatkan bagaimana bootstrap dan pemilihan split berdasarkan Gini Gain membentuk lima pohon. Setiap pohon menghasilkan satu kelas, lalu majority voting menentukan prediksi forest. Pada 15 sampel demonstrasi, hasilnya cocok seluruhnya; performa umum tetap saya nilai menggunakan data hold-out terpisah.”</Card></div>}
      <div className="flex justify-between border-t border-stroke pt-5 dark:border-dark-3"><button type="button" disabled={active === 0} onClick={() => setActive(v => Math.max(0, v - 1))} className="rounded-lg border border-stroke px-4 py-2 text-sm font-semibold text-dark disabled:opacity-40 dark:border-dark-3 dark:text-white">Sebelumnya</button><button type="button" disabled={active === steps.length - 1} onClick={() => setActive(v => Math.min(steps.length - 1, v + 1))} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">Langkah berikutnya</button></div>
    </main>
    <p className="text-xs leading-5 text-dark-5 dark:text-dark-6">Sumber: backend/ml_model/Perhitungan_Manual_Random_Forest_5_Pohon_VOCAVISION_Lokal_Optimasi.ipynb. Angka pemodelan manual dan evaluasi hold-out final ditampilkan terpisah.</p>
  </div>;
}


