Dyson Uzman Servis, tüm Dyson arızalarında en uygun fiyatlı ve müşteri dostu çözümlerle hizmet veren bağımsız bir servis merkezidir.

https://dysonuzmanservis.com ve https://instagram.com/dysonuzmanservis adresinden bize ulaşabilirsiniz.

Hazırlayan: **@dysonuzmanservis**

Bu depo OZ935 V15 (7S) ve Gen5 (10S) tezgâh araçlarını içerir. Atmel SAMD20 aftermarket BMS bu scriptlerin konusu değildir.

| Araç | Aile | Ne yapar |
| --- | --- | --- |
| `pf_reset.py` | V15 | Yalnız PF kaydı + RAM mandalı (`0x20000028`). Koda dokunmaz. |
| `pf_reset_gen5.py` | Gen5 | Aynı, mandal `0x20000030`. |
| `pf1_pf3_patch.py` | V15 | Önce stok kod restore (`0x10000–0x17DFF`), sonra PF1+PF3 yaması. |
| `pf1_pf3_patch_gen5.py` | Gen5 | Aynı akış, Gen5 adresleri ve sağlama toplamı. |

SWD 2–5 kHz. Eski 20–100 kHz oturumları OZ935’te No ACK bırakıyordu. Profil NVM (`0x17E10–0x17F8F`, kapasite `17E18`) **yazılmaz**. `17E00` yama/restore sonunda `0` yapılır.

Yanlış aileye denk gelinirse script durur ve diğer aracı söyler.

---

# Güvenlik uyarısı

Lityum-iyon paket yangın, yanık, zehirli gaz ve yaralanma riski taşır. PF kaydı bir arıza kilididir. Bayrağı silmek hücresel hasarı, düşük voltajı, dengesizliği, şişmeyi veya kısa devreyi gideremez.

Aşağıdaki durumda **hiçbir** aracı kullanmayın:

- Paket şişmiş, çatlamış, delinmiş veya darbe görmüşse
- Elektrolit sızıntısı, tatlı veya solvent kokusu varsa
- Paket sıcaksa, duman çıkarıyorsa veya daha önce alev almışsa
- Hücre voltajı ölçülmeden, arızanın nedeni bilinmiyorsa
- Paket size ait değilse veya üzerinde çalışma yetkiniz yoksa

`pf1_pf3_patch*.py` **PF1 hücre UV ve PF3 dengesizlik korumasını kapatır**. Bu yama açıkken paketi sahaya veya son kullanıcıya vermeyin. Test bitince `restore` çalıştırın.

Bu yazılım olduğu gibi sunulur. **@dysonuzmanservis**, kullanımdan doğan paket hasarı, yangın, yaralanma veya veri kaybından sorumlu değildir.

---

# 1) pf_reset.py — V15 PF bayrak sıfırlama

Kod değişmez. PF1/PF3 korumaları yerinde kalır. Yalnızca `0x17E00` ve V15 RAM mandalı silinir, denetleyici resetlenir.

```bash
python3 pf_reset.py
python3 pf_reset.py -u SERIAL
python3 pf_reset.py --probe atmel-ice
python3 pf_reset.py inspect --probe atmel-ice
```

Gen5 pakette durur; `pf_reset_gen5.py` kullanın.

---

# 2) pf1_pf3_patch.py — V15 stok restore + PF1/PF3

Önceki karışık yamalar (PF2 vb.) sağlama toplamını bozmasın diye **patch her zaman önce stok kodu yazar** (`stock/v15_code.bin`, checksum `CB35F9F2`), sonra yalnız PF1+PF3 sitelerini kapatır (`CB38F9F6`).

`restore` tam stok koda döner (yine yalnız `0x10000–0x17DFF`).

| Ad | Adres | Stok | Yamalı |
| --- | --- | --- | --- |
| pf3-direct | `0x10AF4` | `0x2003D902` | `0x2000D902` |
| pf1 | `0x10B08` | `0xBDFE2001` | `0xBDFE2000` |
| pf3-return | `0x10B24` | `0xBDFE2003` | `0xBDFE2000` |
| checksum | `0x17DFC` | `0xCB35F9F2` | `0xCB38F9F6` |
| PF bayrağı | `0x17E00` | — | `0` |

```bash
python3 pf1_pf3_patch.py inspect
python3 pf1_pf3_patch.py              # stok restore + PF1/PF3
python3 pf1_pf3_patch.py restore      # tam stok kod
```

---

# 3) pf_reset_gen5.py — Gen5 PF bayrak sıfırlama

V15 reset ile aynı; mandal `0x20000030`. V15 pakette durur.

```bash
python3 pf_reset_gen5.py
python3 pf_reset_gen5.py inspect --probe atmel-ice
```

---

# 4) pf1_pf3_patch_gen5.py — Gen5 stok restore + PF1/PF3

Önce `stock/gen5_code.bin` (`64DD862C`), sonra PF1+PF3 (`64E08630`). PF2/PF6 sitelerine dokunulmaz.

| Ad | Adres | Stok | Yamalı |
| --- | --- | --- | --- |
| pf3-direct | `0x10B5C` | `0x2003D902` | `0x2000D902` |
| pf1 | `0x10B70` | `0xBDFE2001` | `0xBDFE2000` |
| pf3-return | `0x10B8C` | `0xBDFE2003` | `0xBDFE2000` |
| checksum | `0x17DFC` | `0x64DD862C` | `0x64E08630` |
| PF bayrağı | `0x17E00` | — | `0` |
| RAM mandalı | `0x20000030` | — | `0` |

```bash
python3 pf1_pf3_patch_gen5.py inspect
python3 pf1_pf3_patch_gen5.py
python3 pf1_pf3_patch_gen5.py restore
```

---

# İşlemden sonra

1. SWD kablosunu çıkarın.
2. Paketi güç döngüsüne alın.
3. Hücre voltajlarını ve sıcaklığı kontrol edin.
4. Yama kullandıysanız tezgâh bitince `restore` çalıştırın.
5. Reset sonrası koruma yine yazılırsa fiziksel arıza duruyordur; bayrağı tekrar silmeyin.

---

# Gereksinimler

```bash
python3 -m pip install -r requirements.txt
```

`requirements.txt` içinde `pyocd` vardır. Reset araçları ayrıca J-Link Commander veya OpenOCD kabul eder (`--probe jlink` / `--probe atmel-ice`). Patch araçları pyOCD ile 2–5 kHz bağlanır.

---

# English

Dyson Uzman Servis is an independent service center for Dyson repairs: https://dysonuzmanservis.com · https://instagram.com/dysonuzmanservis

These tools are for OZ935 **V15 7S** and **Gen5 10S** only, not Atmel SAMD20 packs.

| Tool | Family | Action |
| --- | --- | --- |
| `pf_reset.py` | V15 | Clear PF flag + RAM latch `0x20000028`. Code untouched. |
| `pf_reset_gen5.py` | Gen5 | Same, latch `0x20000030`. |
| `pf1_pf3_patch.py` | V15 | Full stock code restore (`0x10000–0x17DFF`), then PF1+PF3 patch. |
| `pf1_pf3_patch_gen5.py` | Gen5 | Same flow with Gen5 sites/checksum. |

SWD runs at 2–5 kHz (20–100 kHz caused No ACK). Factory profile NVM `0x17E10–0x17F8F` is never written. `17E00` is cleared to 0 after patch/restore. Wrong family is refused.

## Safety

A lithium-ion pack can cause fire, burns, toxic gas, and injury. Clearing a PF flag does not repair cells. Do not use on swollen, leaking, hot, or unmeasured packs.

`pf1_pf3_patch*.py` **disables PF1 undervoltage and PF3 imbalance**. Do not ship a patched pack. Run `restore` when the bench test is done.

Software is provided as is. **@dysonuzmanservis** is not responsible for pack damage, fire, injury, or data loss.

## V15 reset

```bash
python3 pf_reset.py
python3 pf_reset.py inspect --probe atmel-ice
```

## V15 patch (stock restore first, so leftover PF2/other edits cannot break the checksum)

```bash
python3 pf1_pf3_patch.py inspect
python3 pf1_pf3_patch.py           # restore stock code, then PF1+PF3
python3 pf1_pf3_patch.py restore   # covered region back to stock CB35F9F2
```

## Gen5 reset / patch

```bash
python3 pf_reset_gen5.py
python3 pf1_pf3_patch_gen5.py inspect
python3 pf1_pf3_patch_gen5.py
python3 pf1_pf3_patch_gen5.py restore
```

Gen5 PF1+PF3 checksum is `64E08630` (stock `64DD862C`). PF2/PF6 producers are left stock.

## After any run

Disconnect SWD, power-cycle, measure cells. If protection returns after reset-only, the physical fault is still present.
