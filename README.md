# Borç Planlayıcı

Windows için Türkçe borç, harcama ve taksit planlama programı.

- Her ay elinizde ne kalacağını görün.
- Borcun ay ay nasıl azalacağını ve hangi ay borçsuz kalacağınızı görün.
- Yeni bir taksite girmeden önce aylara etkisini görün ("Alırsam ne olur?").
- Fazladan ödeme yaparsanız borcun ne zaman biteceğini görün (erken kapatma).
- Ay sonunda artan para birikime eklenir; açık verilen ay birikimden düşer ve grafikte görünür.

## Kurulum

1. [Releases](https://github.com/basrisahin0/borc-planlayici/releases/latest) sayfasından `BorcPlanlayici.exe` dosyasını indirin.
2. İstediğiniz bir klasöre koyup çalıştırın. Kurulum gerekmez.

> Dosya imzasız olduğu için Windows SmartScreen ilk açılışta uyarı verebilir:
> **Ek bilgi → Yine de çalıştır**.

## Güncelleme

Program açılışta GitHub'da yeni sürüm olup olmadığına bakar. Varsa sol menünün altında
**Yeni sürüm** düğmesi çıkar. Yeni `.exe`'yi indirip eskisinin yerine koymanız yeterlidir.

Verileriniz programın yanında değil, ayrı bir klasörde durur. Bu yüzden güncellemede kaybolmaz.
Yeni sürüm veri yapısını değiştirirse, değişiklikten önce otomatik yedek alınır.

## Verileriniz nerede?

```
%APPDATA%\BorcPlanlayici\borcplan.db        ← bütün veriler
%APPDATA%\BorcPlanlayici\yedekler\          ← otomatik yedekler
```

**Ayarlar ve yedek** ekranından şunları yapabilirsiniz:

- Yedek alma
- Yedekten geri yükleme (yüklemeden önce mevcut veri otomatik yedeklenir)
- Excel'e aktarma
- Veri klasörünü açma

Repoda, kodda ve testlerde hiçbir gerçek veri yoktur. `.gitignore` dosyası `*.db`,
`*.xlsx` ve yedek dosyalarını dışarıda tutar.

## Hesap kuralları

| Kural | Açıklama |
|---|---|
| Hesap kesimi | Her ayın 1'i. Kart borcunun tamamı aynı gün ödenir, maaş da o gün yatar. |
| Ekstre dönemi | Ayın 2'sinden sonraki ayın 1'ine kadar (1'i dahil) yapılan kart harcamaları o 1'indeki ekstreye girer. |
| İlk ödeme | 1 Ocak 2027. Ayarlar ekranından değiştirilebilir. |
| Başlangıç borcu | İlk ekstreye girecek, programa tek tek **girilmemiş** harcamaların toplamı (**taksitler hariç**). Taksitler ve tek tek girilen harcamalar ayrı sayıldığı için hiçbir şey iki kez sayılmaz. |
| Taksit | Aylık tutar × kalan sayı. İlk ödeme ayı, alış tarihinden kendiliğinden bulunabilir. |
| Nakit harcama | Kart yerine "Nakit / hesaptan" seçilen harcama, yapıldığı ayın giderine yazılır. |
| Ay sonu kalan | Gelir (maaş + ek gelirler) − ödemeler. Ödemeler türe göre ayrılır: **taksitler** (kart ve kredi), **gündelik harcamalar** (kartla ve nakit), **sabit giderler** (kira, fatura vb.) ve yalnız ilk ay **devreden kart borcu**. Ödeme tablosunda karta göre görünüm de var. |
| Birikim | Ay sonu kalanların toplamı. Açık verilen ay birikimden düşer. |
| Gelecek aylar | Henüz yapılmamış harcamalar için tahmin yapılmaz. Taksitler ve tekrarlı giderler kendiliğinden yansır. |
| Erken kapatma | Faiz dikkate alınmaz. Fazladan ödeme seçilen sıraya göre taksitlerin sonundan düşülür. |
| Para | Bütün tutarlar kuruş cinsinden tam sayı (`int`) tutulur. Hesaplarda `float` kullanılmaz. |

## Kısayollar

| Tuş | İş |
|---|---|
| `Ctrl+N` | Hızlı harcama penceresi (her ekrandan) |
| `Enter` | Formu kaydet. Hızlı harcamada kaydedip yeni girişe hazırlar. |
| `Esc` | Pencereyi kapat |
| `Alt+Z` / `Alt+K` | Hızlı harcamada zorunlu / keyfi |
| `Delete` | Listede seçili kaydı sil (onay sorulur) |
| Çift tık | Listede düzenle. Ödeme tablosunda o ayın dökümü. |

## Geliştirme

Gerekenler: Python 3.12 (tkinter dahil).

```bash
python -m venv .venv
```

```bash
.venv\Scripts\activate
```

```bash
pip install -r requirements-dev.txt
```

```bash
python calistir.py
```

```bash
python -m pytest
```

Geliştirirken gerçek verilerinize dokunmamak için başka bir veri klasörü verebilirsiniz:

```bash
set BORCPLAN_VERI_DIZINI=C:\gecici\borcplan-deneme
```

Yerelde `.exe` derlemek için:

```bash
pyinstaller --noconfirm --onefile --windowed --name BorcPlanlayici --icon assets/simge.ico --add-data "assets/simge.ico;assets" --collect-data customtkinter --paths src calistir.py
```

## Yeni sürüm yayınlama

İki yol var:

- **GitHub sitesinden:** **Actions → Sürüm yayınla → Run workflow**'a basın, sürüm numarasını yazın (ör. `0.2.0`).
- **Komut satırından:** `v` ile başlayan bir sürüm etiketi gönderin (aşağıda).

Her iki yolda da GitHub Actions şunları yapar:

1. Testleri çalıştırır.
2. `.exe`'yi derler.
3. Derlenen `.exe`'nin öz testini yapar.
4. `.exe`'yi Release'e yükler.

```bash
git tag v0.2.0
```

```bash
git push origin v0.2.0
```

Etiketteki sürüm numarası programın içine de yazılır. Yeni sürüm denetimi bu numarayı kullanır.

## Proje yapısı

```
src/borcplan/
  core/      hesap mantığı (arayüzden bağımsız, saf Python)
    ay.py        ay indeksleri, ekstre dönemi
    para.py      kuruş ↔ metin ("1.234,56 ₺")
    hesap.py     aylık nakit akışı, birikim, kalan borç, döküm
    senaryo.py   "Alırsam ne olur?", erken kapatma
    girdi.py     tarih ve sayı ayrıştırma
  data/      SQLite deposu, şema göçleri, yedek
  export/    Excel'e aktarma
  update/    GitHub Releases sürüm denetimi
  ui/        CustomTkinter ekranları ve Matplotlib grafikleri
tests/       birim testleri (yalnız uydurma veri)
```
