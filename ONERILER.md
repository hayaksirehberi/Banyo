# Banyo — Geliştirme Önerileri (v1.1.0 İncelemesi)

> **Bağlam:** Bu belge, `v1.1.0` (`5729a70`) commit'inin kod ve dokümantasyon incelemesinden çıkan önerileri listeler.  
> **Tarih:** 2026-07-02  
> **Revizyon:** 2026-07-02 — Claude Fable incelemesi sonrası P1 düzeltildi, öncelik sırası güncellendi.  
> **Amaç:** Katkıcılar için tartışmaya açık, önceliklendirilmiş bir yol haritası.

---

## Fable İncelemesi — Özet

Claude Fable belgeyi kod üzerinden (salt okuma) doğruladı. Genel verdikt: **büyük ölçüde haklı ve kaliteli**, ancak P1 teşhisi hatalıydı.

| Madde | Fable kararı |
|---|---|
| **P5** | ✅ Tamamen doğru. En kolay ve en haklı ilk adım. |
| **P2** | ✅ Doğru. B&W print yolu gerçekten eksik; birleştirme mantıklı. |
| **P3, P4, P6–P9** | ✅ Makul, aciliyeti düşük. Sıralama mantıklı. |
| **P1** | ⚠️ **Teşhis hatalı** — "çifte log" yok; dokümantasyon önerisi yine de değerli ama "en büyük teknik risk" etiketi abartı. |
| **Dışarıda bırakılanlar** | ✅ Adil okuma; grain/halation kararları doğru yorumlanmış. |

**Önerilen uygulama sırası (Fable):** P5 → P2 → P1 (sadece README workflow notu).

---

## v1.1.0'da Zaten Çözülenler

Önceki incelemede öne çıkan birçok madde bu sürümde uygulanmış durumda:

| Önceki öneri | v1.1.0 durumu |
|---|---|
| ACES / DWG girişi | ✅ DaVinci Intermediate, ARRI LogC3, Sony S-Log3, ACEScct eklendi |
| Derin gölge sıkışması | ✅ Toe expansion fog'dan **önce**; pre-curve flare `0.004` → `0.010` |
| WB'nin exposure kaydırması | ✅ Temperature/Tint luma-normalize (Rec.709 ağırlıkları) |
| Çıkış uzayı belirsizliği | ✅ README'de tone-mapped çıkış ve Look Amount bypass-blend açıklandı |
| Kurulum sürtünmesi | ✅ `install-macos.command` + `install-windows.bat` |
| Cross-platform güvenlik | ✅ `.gitattributes` — `.dctl` için LF zorunluluğu |
| Sürüm takibi | ✅ `CHANGELOG.md` eklendi |
| UI workflow | ✅ Slider'lar grading akışına göre yeniden sıralandı |
| Filmic Log Mapping | ✅ Varsayılan ON; stoklar bu uzayda tune edilmiş |

Özellikle gölge pipeline sıralaması (`naka` → toe expand → fog) doğru ve hedefli bir düzeltme. Parade'deki "yüksek ama sıkışık bant" imzasını doğrudan adresliyor.

---

## Öncelikli Öneriler

### 🟡 P1 — Log giriş + Filmic Log Mapping (README workflow notu)

> **Revizyon (Fable):** İlk sürümdeki "çifte log" teşhisi **hatalıydı**. Kodda (`Banyo.dctl:180→202`) tüm log girişler önce **lineere decode** ediliyor, ardından her kaynak aynı `lin_to_cineon^2.4` working space'ine gidiyor. ACEScct de Rec.709 da aynı uzayda buluşuyor — çifte log encoding yok.

**Gerçek durum:** Pipeline tutarlı ve kasıtlı:

```
Rec.709 / LogC3 / ACEScct / …  →  linear (decode)  →  (Cineon(linear))^2.4  →  naka
```

**Geçerli nokta:** Log kaynaklar daha geniş dinamik aralık taşıdığı için look Rec.709'a göre **farklı oturabilir** — bu bir bug değil, kaynak karakteristiği farkı. Colorist'lerin bunu bilmesi faydalı.

**Öneri (düşük aciliyet — kod değişikliği gerekmez):**

README workflow bölümüne kısa bir not / tablo ekle:

| Input | Filmic Log Mapping | Not |
|---|---|---|
| Rec.709 timeline | ON (varsayılan) | Tune edilmiş yol |
| DaVinci Intermediate | ON | DWG pipeline |
| ACEScct / LogC3 / S-Log3 | ON (varsayılan) | Aynı working space; daha geniş DR → exposure/contrast ayarı gerekebilir |
| Creative / sert look | OFF dene | Raw linear → naka, daha kontrastlı |

**Kaldırılan öneriler:** Otomatik `filmic_map` OFF ve input-aware remap — gereksiz; mevcut mimari doğru.

**Öncelik:** Dokümantasyon iyileştirmesi; acil düzeltme değil.

---

### 🟠 P2 — B&W print yolunu `apply_print()` ile birleştir

**Sorun:** Renkli yol `apply_print()` kullanıyor; B&W yolunda print mantığı ayrı ve eksik — split-tone, midtone saturation, highlight desat yok:

```c
// Banyo.dctl ~251-260 — sadece contrast + black lift
if (print_look != PNONE && print_strength > 0.0f) {
    float pc = 1.22f, blk = 0.0f;
    ...
    v = lerpf(v, pv, print_strength);
}
```

**Öneri:** `apply_print(make_float3(v, v, v), print_look, print_strength).x` ile tek kaynak. B&W'de Bleach Bypass, Teal & Orange, Vintage Fade tutarlı çalışır.

**Etki:** Kod tekrarı azalır; B&W print look'ları renkli yol ile parity kazanır.

---

### 🟠 P3 — Stok parametrelerini tabloya taşı

**Sorun:** 17 stok hâlâ `transform()` içinde ~18 satırlık `if/else` zincirinde. Yeni stok eklemek, mevcut stoku ayarlamak veya stokları karşılaştırmak zor.

**Öneri:** DCTL'de sabit dizi veya `switch` ile `StockParams` yapısı:

```c
// Örnek yapı (DCTL uyumluluğu doğrulanmalı)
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

**Etki:** Bakım kolaylığı, yeni stok ekleme süresi kısalır, parametre diff'leri okunabilir olur.

---

### 🟡 P4 — Eksik log formatları

Mevcut kapsam iyi; pratikte sık görülen formatlar eksik:

| Format | Not |
|---|---|
| RED Log3G10 | RED kameralar yaygın |
| Canon Log2 / Log3 | Sinema/hybrid segment |
| Panasonic V-Log | GH / S serisi |
| ARRI LogC4 | Yeni ARRI kameralar |
| LogC3 EI seçimi | Şu an sadece EI 800 sabit |

**Öneri:** Öncelik sırası: RED Log3G10 → Canon Log3 → V-Log. EI seçimi ayrı slider veya combo olabilir.

---

### 🔴 P5 — Sürüm / release hijyeni

| Madde | Durum |
|---|---|
| `CHANGELOG.md` | `[1.1.0] — Unreleased` yazıyor; commit mesajı `v1.1.0` |
| Git tag | `v1.0.0` var, **`v1.1.0` tag'i yok** |
| DCTL sürüm sabiti | Dosya içinde `BANYO_VERSION` yok |

**Öneri:**

```c
// Banyo.dctl başlığına
#define BANYO_VERSION "1.1.0"
```

- `CHANGELOG.md` → `[1.1.0] — 2026-07-02`
- `git tag v1.1.0 && git push origin v1.1.0`

---

### 🟡 P6 — Linux kurulum scripti

Windows (`install-windows.bat`) ve macOS (`install-macos.command`) var. Linux sadece README'de manuel.

**Öneri:** `install-linux.sh` — hedef: `~/.local/share/DaVinciResolve/LUT/` veya `/opt/resolve/LUT/`

---

### 🟢 P7 — Python referans implementasyonu

DCTL'de unit test yok. `tools/banyo_ref.py` ile:

- `naka`, log decode fonksiyonları, shadow pipeline
- Sentetik test görselleri (parade doğrulama)
- Stok parametre değişikliklerinde regresyon (`pytest` + numpy)
- PR review'da "beklenen RGB" karşılaştırması

**Etki:** Uzun vadede en güvenilir kalite kapısı. Özellikle gölge fix'i gibi hassas değişikliklerde kritik.

---

### 🟢 P8 — Dağıtım: PowerGrade preset'leri

Kod değişikliği gerektirmez. Örnek `.drx` dosyaları:

- Portra 400 + Kodak 2383 (varsayılan look)
- Velvia 50 + None (slide negatif)
- Tri-X 400 + Bleach Bypass
- Cinestill 800T + Teal & Orange

**Etki:** Yeni kullanıcı onboarding'i dramatik iyileşir.

---

### 🟢 P9 — Referans görseller

`assets/reference/` altında her stok + print kombinasyonu için 1–2 referans still (aynı sahne). README'de "expected look" bölümü.

**Etki:** Kullanıcı güveni, PR review, sosyal medya paylaşımı.

---

## Bilinçli Olarak Dışarıda Bırakılanlar

README bunları bilinçli tasarım kararı olarak belgeliyor — **eksiklik değil**:

| Özellik | Neden dışarıda |
|---|---|
| **Grain** | DCTL API'sinde frame clock yok → animasyonlu grain imkansız |
| **Halation** | Resolve Film Grain + Halation OFX ile eşleştirme önerilmiş |
| **Gate weave** | Texture plugin alanı |
| **Spektral simülasyon** | Look engine; datasheet/spektral model değil |

Bu ayrım "tembel mühendislik" değil — DCTL'nin sınırları içinde doğru scope.

---

## Önerilen Uygulama Sırası

Fable incelemesi sonrası güncellenmiş sıra:

```
P5  v1.1.0 tag + CHANGELOG release       ← en risksiz başlangıç, hemen yapılabilir
P2  B&W print birleştirme                ← kod kalitesi + feature parity
P1  README workflow notu (log input)     ← dokümantasyon only, acil değil
P3  Stok tablosu refactor                ← bakım, yeni stok hazırlığı
P4  RED/Canon/V-Log girişleri            ← kullanıcı değeri
P6  Linux installer                      ← platform parity
P7  Python ref impl                      ← uzun vadeli kalite
P8  PowerGrade preset'leri               ← dağıtım
P9  Referans görseller                   ← pazarlama + QA
```

**v1.1.1 hotfix kapsamı önerisi:** P5 (+ isteğe bağlı P2).  
**v1.2.0 kapsamı önerisi:** P2 + P1 (README) + P3 veya P4.

---

## Açık Sorular

1. **P3:** DCTL'de `struct` + sabit dizi tüm backend'lerde (Metal/CUDA/OpenCL) derleniyor mu?
2. **P7:** Python ref impl repo içinde `tools/` mi, ayrı `banyo-tools` repo'su mu?
3. **Look Amount blend:** Bypass-blend (ham input pixel) bilinçli kalacak mı?
4. ~~P1 log/Filmic Mapping~~ — **Kapandı (Fable):** Mevcut mimari doğru; sadece README notu yeterli.

---

*Belge Fable incelemesiyle revize edildi. Uygulama öncesi onay beklenir.*