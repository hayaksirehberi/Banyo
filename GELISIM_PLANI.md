# Banyo — Gelişim Planı (Tartışma Sonucu)

> **Durum:** İki inceleyici (Grok + Claude Fable) arasında beş tur tartışma tamamlandı; tüm görüş ayrılıkları kapandı.  
> **Sürüm:** Bu belge nihai uzlaşılmış planı kayıt altına alır.  
> **Tarih:** 2026-07-02  
> **Uygulama:** Fable onayı sonrası başlatıldı (2026-07-02).

---

## Amaç

Banyo v1.1.0 sağlam bir temel sunuyor. Bu plan, “ne eksik?” sorusundan ziyade **sıradaki yatırımın nereye gideceğini** tanımlar. Her madde kanıta dayalı kararlarla belirlendi; semver, test kapsamı ve bağımlılık sırası tartışılarak netleştirildi.

---

## Tartışma Özeti

| Konu | İlk öneri (Grok) | Sonuç (uzlaşı) |
|---|---|---|
| Tag zamanlaması | Şimdi tag'le | ✅ Şimdi — tag tarihsel etiket, mükemmellik sertifikası değil |
| P2 sürümü | v1.1.1 patch | ✅ v1.2.0 minor — görünür look değişimi patch değil |
| P4 ilk format | RED Log3G10 | ✅ Talep yoksa hiç ekleme; opsiyonel LogC4 (~10 satır) |
| P7 zamanlaması | v2.0.0 | ✅ v1.2.0 çekirdek, **P3'ten önce** |
| P3 bağımlılığı | Koşullu derleme testi | ✅ Derleme testi + **golden renk testi**; golden yeşil değilse merge yok |
| Golden kapsamı | Minimal (~50 vektör) | ✅ **Geniş grid** — maliyet ihmal edilebilir, P2 doğrulaması için zorunlu |

**Kaldırılanlar:** `v1.1.1` ara sürümü, acil RED Log3G10 önceliği, P7 → v2.0.0 ertelemesi.

---

## Sürüm Haritası

```
v1.1.0  (mevcut — şimdi)
  └── Faz 0: git tag v1.1.0 + CHANGELOG tarihi düzeltmesi

v1.2.0  (minor)
  ├── Faz 1: P7-çekirdek (geniş grid golden) — P2 ÖNCESİ kayıt
  ├── Faz 2: P2 — B&W print → apply_print() birleştirme
  ├── Faz 3: README log input workflow notu
  ├── Faz 4: PowerGrade preset'leri (4 adet)
  ├── Faz 5: (opsiyonel) ARRI LogC4 — somut talep yoksa atla
  └── Faz 6: P3 — stok tablosu refactor (golden + derleme testi yeşilse)

v1.3.0+  (gelecek)
  ├── Ek log formatları (RED Log3G10, Canon Log3, V-Log) — talebe göre
  ├── Linux installer (install-linux.sh)
  ├── Referans görseller (PowerGrade export'undan türetilir)
  └── Tam P7 + CI (opsiyonel)
```

---

## Faz 0 — Release hijyeni (v1.1.0)

**Kapsam:**

- `CHANGELOG.md`: `[1.1.0] — Unreleased` → `[1.1.0] — 2026-07-02` (veya tag günü)
- `git tag v1.1.0 && git push origin v1.1.0`
- İsteğe bağlı: `Banyo.dctl` başlığına `#define BANYO_VERSION "1.1.0"`

**Efor:** ~15 dakika  
**Risk:** Sıfır  
**Gerekçe:** Commit mesajı zaten `v1.1.0`; tag geciktirmek tarihi bulanıklaştırır. B&W print tutarsızlığı v1.0.0'dan beri var — v1.1.0'ı bekletecek regresyon değil.

---

## Faz 1 — P7-çekirdek: Golden test altyapısı

**Amaç:** Refactor ve P2 öncesi/sonrası renk doğruluğunu kanıtlamak. Derleme testi yalnızca syntax kanıtlar; **yanlış taşınmış sabit sessiz look drift üretir** — golden bunu yakalar.

### Dosya yapısı

```
tools/
  compare.py          # --record, --check, --record --only <hücre>
  golden/
    golden.json       # hücre bazlı yapı (aşağıda)
    diff-report.md    # --check tarafından üretilen hücre diff raporu
  requirements.txt    # numpy (tek bağımlılık)
```

> **Not (input_cs):** Geniş grid şu an **Rec.709 giriş** varsayımıyla çalışır (`input_cs` ekseni yok). P2 ve P3 decode'a dokunmadığı için yeterli. Faz 5 (LogC4) veya decode değişikliklerinde `cells.decode.LOGC3` gibi ayrı küçük vektör seti eklenmeli.

### Golden JSON yapısı (hücre bazlı)

Tek dev dosya yerine boyut eksenlerine göre anahtarlama:

```json
{
  "meta": { "version": "1.1.0", "recorded_at": "..." },
  "cells": {
    "PORTRA400": {
      "KODAK2383": {
        "filmic_on":  [ { "in": [0.18, 0.18, 0.18], "out": [0.12, 0.11, 0.13] }, ... ],
        "filmic_off": [ ... ]
      },
      "PNONE": { ... }
    },
    "TRIX400": { ... }
  }
}
```

`--check` çıktısı hangi hücrenin kırıldığını okunabilir şekilde raporlar. Kasıtlı değişikliklerde yalnızca ilgili hücreler yeniden kaydedilir:

```bash
python tools/compare.py --record --only bw-prints
```

### Kapsam: geniş grid (zorunlu)

Test edilen şey saf matematik — Resolve, GPU, render yok.

| Eksen | Değer |
|---|---|
| Vektörler | 50 sabit (R,G,B) üçlüsü |
| Stoklar | 17 |
| Print look | 7 |
| Filmic Mapping | ON + OFF |

**Toplam:** 50 × 17 × 7 × 2 ≈ **11.900 değerlendirme** — numpy'da milisaniyeler; `golden.json` birkaç MB.

> **Neden minimal yetmez:** P2 tam olarak **B&W × print** kesişimini değiştirir. Print'siz minimal set P2'nin değiştirdiği yolu görmez; “golden ile doğrula” vaadi boş kalır.

### Vektör seçimi (50 üçlü)

Uçlarda sessiz sabit hataları yakalamak için şunlar **dahil edilmeli**:

| Kategori | Örnek | Neden |
|---|---|---|
| Tam siyah | `(0, 0, 0)` | Fog / toe tabanı |
| Fog seviyesi gölgeler | `(0.02, 0.018, 0.019)` vb. | Toe fix bölgesi (v1.1.0'un kritik alanı) |
| Orta gri | `(0.18, 0.18, 0.18)` | Mid-gray referans |
| Highlight | `(0.85, 0.82, 0.78)` | Bleach / shoulder |
| Süper-beyaz | `(1.2, 1.1, 1.0)` | Log kaynaklardan gelen >1.0 değerler |
| Tek kanal saturated | `(1.0, 0.0, 0.0)`, `(0, 1.0, 0)` | Chroma rolloff / gamut uçları |
| B&W luminance karışımı | çeşitli RGB → aynı luma | B&W yolu doğrulama |

### Python port kapsamı (çekirdek)

Tam pipeline gerekmez; şu zincir yeterli:

- Log/display decode (input_cs'e göre)
- Exposure, luma-normalize WB
- Filmic Log Mapping (ON/OFF)
- Pre-curve flare
- Naka–Rushton (stok parametreleri)
- Shadow lift (fog öncesi)
- Base fog, contrast+pivot
- Saturation, highlight bleach
- `apply_print()`
- (B&W yolu ayrı branch)

Stok parametreleri tek kaynak: `Banyo.dctl`'den senkronize (manuel kopya veya ileride parse).

### Kritik iş akışı (P2 öncesi)

```bash
# 1. v1.1.0 baseline — P2'dan ÖNCE
python tools/compare.py --record
# → golden.json kaydedilir

# 2. P2 uygulandıktan sonra
python tools/compare.py --check
# Beklenen: yalnızca B&W × print hücreleri kızarır
# Renkli yol + print'siz B&W bit-exact kalır

# 3. Kasıtlı B&W değişikliği onaylandıktan sonra
python tools/compare.py --record --only bw-prints
# → CHANGELOG: "yalnızca B&W+print kombinasyonları etkilendi; diff raporu ektedir"
```

**Efor:** ~yarım gün (CI şart değil)  
**Risk:** Düşük — repo dışı davranışı etkilemez

---

## Faz 2 — P2: B&W print birleştirme (v1.2.0)

**Değişiklik:** B&W yolundaki ayrı print bloğu (`Banyo.dctl` ~251–260) kaldırılır; renkli yol ile aynı kaynak kullanılır:

```c
// Hedef (özet)
float3 bw = make_float3(v, v, v);
bw = apply_print(bw, print_look, print_strength);
v = bw.x;
```

**Semver:** v1.2.0 **minor** — `apply_print` luminance'a uygulanınca `sTint`/`hTint` gri ton dağılımını değiştirir; görünür look değişimi.

**Doğrulama:** Faz 1 golden — P2 öncesi kayıt + sonrası `--check` ile yalnızca bw×print hücrelerinin değiştiğinin kanıtı.

**CHANGELOG metni (öneri):**

> B&W stocks now use the full `apply_print()` path (split-tone, midtone sat, highlight desat). Only B&W × print combinations are affected; color path unchanged. See `tools/golden/diff-report.md`.

---

## Faz 3 — README workflow notu

**Kapsam:** Log input + Filmic Log Mapping için kısa tablo. **Kod değişikliği yok.**

| Input | Filmic Log Mapping | Not |
|---|---|---|
| Rec.709 timeline | ON (varsayılan) | Tune edilmiş yol |
| DaVinci Intermediate | ON | DWG pipeline |
| ACEScct / LogC3 / S-Log3 | ON | Tüm kaynaklar aynı working space'e decode edilir; geniş DR → exposure/contrast ayarı gerekebilir |
| Creative / sert look | OFF dene | Raw linear → naka |

> **Not:** “Çifte log” yok — tüm girişler önce lineere decode, sonra `lin_to_cineon^2.4` working space (Fable doğruladı).

---

## Faz 4 — PowerGrade preset'leri

**Kapsam:** 4 `.drx` dosyası (kod değişikliği yok):

| Preset | Stok | Print |
|---|---|---|
| Varsayılan sinema | Portra 400 | Kodak 2383 |
| Slide negatif | Velvia 50 | None |
| B&W sinematik | Tri-X 400 | Bleach Bypass |
| Tungsten neon | Cinestill 800T | Teal & Orange |

Referans görseller bu preset'lerin export'undan türetilir — ayrı çekim gerekmez.

---

## Faz 5 — (Opsiyonel) ARRI LogC4

**Koşul:** Somut kullanıcı talebi yoksa **atla**.

**Gerekçe:** LogC3 zaten var; LogC4 aynı matematik ailesi (~10 satır). RED Log3G10 ve diğer formatlar talep kanıtı olmadan spekülasyon — v1.3.0'a ertelenir.

---

## Faz 6 — P3: Stok tablosu refactor

**Önkoşullar (ikisi de yeşil olmadan merge yok):**

1. **Golden `--check`** — refactor sonrası tüm hücreler bit-exact (veya bilinçli diff dokümante)
2. **DCTL derleme testi** — `__CONSTANT__` struct array minimal dosya; Metal + en az bir Windows backend (CUDA veya OpenCL)

**Hedef yapı (DCTL uyumluluğu doğrulanınca):**

```c
struct StockParams {
    float kR, kG, kB;
    float nR, nG, nB;
    float3 blackTint;
    float sat_base;
    float bleach;
    int isBW;
    float3 bwW;
};
```

**Risk:** Orta — yanlış sabit taşıma sessiz drift; golden olmadan refactor yapılmaz.

---

## Tartışmaya Kapalı (Plana Alınmaz)

README'de gerekçelendirilmiş; yeniden açılmaz:

| Konu | Neden |
|---|---|
| Grain | DCTL API'de frame clock yok |
| Halation | Resolve Film Grain + Halation OFX |
| Gate weave | Texture plugin alanı |
| Spektral / datasheet emülasyon | Look engine; kapsam dışı |
| Input auto-detect | DCTL timeline metadata okuyamaz |
| Filmic Log Mapping mimari değişikliği | Mevcut pipeline doğru (Fable doğruladı) |
| Minimal golden set | P2 doğrulaması için yetersiz (Fable doğruladı) |

---

## Bağımlılık Grafi

```
Faz 0 (tag)
    │
    ▼
Faz 1 (P7 golden) ──record──► golden.json (v1.1.0 baseline)
    │
    ▼
Faz 2 (P2) ──check──► yalnız bw×print hücreleri değişir
    │
    ├──► Faz 3 (README)
    ├──► Faz 4 (PowerGrade)
    ├──► Faz 5 (LogC4, opsiyonel)
    │
    ▼
Faz 6 (P3) ──requires──► golden check ✓ + DCTL compile test ✓
```

---

## İnceleme Notları (Fable kontrol listesi)

Dosya yazıldıktan sonra Fable şunları doğrular:

- [ ] Golden spec dört unsuru eksiksiz: geniş grid, P2 öncesi `--record`, hücre bazlı yapı, uç vektör listesi
- [ ] Sürüm haritası son haliyle (`v1.1.1` yok, P2 → v1.2.0)
- [ ] “Tartışmaya kapalı” bölümü korunmuş
- [ ] P7 → P3 bağımlılığı açık
- [ ] P2 semver gerekçesi (minor) belgelenmiş

---

## Referanslar

- `ONERILER.md` — ilk inceleme + Fable revizyonu
- `CHANGELOG.md` — mevcut sürüm notları
- Tartışma geçmişi — Grok ↔ Fable, 2026-07-02

---

## Uygulama Durumu (2026-07-02)

| Faz | Durum |
|---|---|
| Faz 0 — tag + CHANGELOG v1.1.0 | ✅ CHANGELOG tarihi; `v1.1.0` tag mevcut |
| Faz 1 — P7 golden grid | ✅ `tools/compare.py`, `golden.json`, `diff-report.md` |
| Faz 2 — B&W `apply_print` | ✅ 36 hücre kasıtlı değişti, golden güncellendi |
| Faz 3 — README workflow | ✅ Input + Filmic tablosu |
| Faz 4 — PowerGrade | ✅ `presets/*.json` manifestleri |
| Faz 5 — LogC4 | ⏭ Atlandı (talep yok) |
| Faz 6 — stok tablosu | ✅ `__CONSTANT__` arrays; golden yeşil |

*v1.2.0 Unreleased — CHANGELOG güncellendi.*

### Push öncesi kontrol (Resolve — kullanıcı)

- [ ] `Banyo.dctl` Resolve'da derleniyor (`__CONSTANT__` tabloları)
- [ ] `tools/dctl_array_test.dctl` isteğe bağlı derleme testi
- [ ] Görüntü smoke test (en az bir renkli + bir B&W stok)
- [ ] Sonra: `git push` + `v1.2.0` tag