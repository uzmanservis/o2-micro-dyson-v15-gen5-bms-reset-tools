Dyson Uzman Servis, tüm dyson arızalarında en uygun fiyatlı ve müşteri dostu çözümlerle hizmet veren bağımsız bir servis merkezidir.

https://dysonuzmanservis.com ve https://instagram.com/dysonuzmanservis adresinden bize ulaşabilirsiniz.

Bu belge iki aracı birlikte kapsar:

- **`pf_reset.py`** — standart akış. Yalnızca kayıtlı PF bayrağını temizler, koruma koduna dokunmaz. (Herkese açık depodaki araç budur.)
- **`pf1_pf3_patch.py`** — tezgâh akışı. Program belleğindeki koruma üreten kod sözcüklerini değiştirir. (Yayımlanmaz.)

---

# 1) pf_reset.py — standart PF bayrak sıfırlama

Hazırlayan: **@dysonuzmanservis**

`pf_reset.py`, kayıtlı kalıcı arıza (PF) bayrağını ve bu bayrağın RAM kopyasını siler, ardından denetleyiciyi resetler. Program koduna dokunmaz. PF1 hücre düşük voltaj koruması ve PF3 hücre dengesizliği koruması yerinde kalır.

## Güvenlik uyarısı

Lityum-iyon pil paketi yangın, yanık, zehirli gaz ve yaralanma riski taşır. PF kaydı bir arıza kilididir. Bu aracı çalıştırmak hücresel hasarı, düşük voltajı, dengesizliği, şişmeyi, sızıntıyı veya kısa devreyi gideremez.

Aşağıdaki durumda aracı kullanmayın:

- Paket şişmiş, çatlamış, delinmiş veya darbe görmüşse
- Elektrolit sızıntısı, tatlı veya solvent kokusu varsa
- Paket sıcaksa, duman çıkarıyorsa veya daha önce alev almışsa
- Hücre voltajı ölçülmeden, arızanın nedeni bilinmiyorsa
- Paket size ait değilse veya üzerinde çalışma yetkiniz yoksa

Fiziksel arıza duruyorsa batarya yönetim sistemi korumayı yeniden yazabilir ve paket yine açılmayabilir. Bayrağı silmek, arızalı bir paketi güvenli yapmaz.

SWD bağlantısı sırasında kısa devre oluşturmayın. İşlem bitince hata ayıklama kablosunu çıkarın ve paketi güç döngüsüne alın. Uygun göz ve el koruması kullanın. Yakında çalışır durumda bir yangın söndürücü bulundurun.

## Ne silinir

| Kayıt | Adres | İşlem |
| --- | --- | --- |
| PF bayrağı | `0x00017E00` | kelime `0` |

Ardından denetleyici resetlenir. Program belleğindeki koruma kodu değiştirilmez.

## Kullanım

```bash
python3 pf_reset.py                          # pyOCD, takılı prob
python3 pf_reset.py -u SERIAL                # pyOCD, seçilen prob UID
python3 pf_reset.py --probe jlink            # takılı olan SEGGER J-Link
python3 pf_reset.py --probe atmel-ice        # herhangi bir Atmel-ICE
python3 pf_reset.py inspect --probe atmel-ice
```

`inspect` yalnızca okur. Argümansız çalıştırma bayrağı siler ve denetleyiciyi resetler.

## İşlemden sonra

1. SWD kablosunu çıkarın.
2. Paketi güç döngüsüne alın.
3. Hücre voltajlarını ve sıcaklığı kontrol edin.
4. Paket yeniden korumaya geçerse hücre veya paket arızası duruyordur. Bayrağı tekrar silmeyin. Paketi servis dışına alın.

---

# 2) pf1_pf3_patch.py — PF1 + PF3 yaması (tezgâh)

Hazırlayan: **@dysonuzmanservis**

`pf1_pf3_patch.py`, program belleğindeki PF üreten kod sözcüklerini değiştirir, dengeleyici sağlama toplamını yazar, ardından PF bayrağı ile RAM mandalını temizleyip denetleyiciyi resetler.

## Güvenlik uyarısı

Bu araç iki batarya güvenlik mekanizmasını **kapatır**: PF1 hücre düşük voltaj (undervoltage) koruması ve PF3 hücre dengesizliği (imbalance) koruması. Bu korumalar kapalıyken arızalı veya dengesiz bir hücre paketi durdurmaz; lityum-iyon paketlerde bu aşırı deşarj, ısınma, şişme ve yangın riski demektir.

Aşağıdaki durumda aracı kullanmayın:

- Paket şişmiş, çatlamış, delinmiş veya darbe görmüşse
- Elektrolit sızıntısı, tatlı veya solvent kokusu varsa
- Paket sıcaksa, duman çıkarıyorsa veya daha önce alev almışsa
- Hücre voltajı ölçülmeden, arızanın nedeni bilinmiyorsa
- PF2 önceden yamalıysa (sağlama toplamı yanlış olur)

Yalnızca kendi tezgâhınızda, yetkili ve kontrollü bir ortamda kullanın. Son kullanıcıya verilecek, sahada çalışacak hiçbir pakete uygulamayın. Test biter bitmez `restore` ile stok duruma dönün. Tezgâhta voltaj ölçer, uygun koruyucu ekipman ve çalışır bir yangın söndürücü bulundurun.

Bu yazılım olduğu gibi sunulur. **@dysonuzmanservis**, aracın kullanımından doğan paket hasarı, yangın, yaralanma veya veri kaybından sorumlu değildir. Aracı çalıştıran kişi riski kendisi kabul eder.

## Ne değişir

| Ad | Adres | Stok | Yamalı |
| --- | --- | --- | --- |
| pf3-direct | `0x00010AF4` | `0x2003D902` | `0x2000D902` |
| pf1 | `0x00010B08` | `0xBDFE2001` | `0xBDFE2000` |
| pf3-return | `0x00010B24` | `0xBDFE2003` | `0xBDFE2000` |
| checksum | `0x00017DFC` | `0xCB35F9F2` | `0xCB38F9F6` |
| PF bayrağı | `0x00017E00` | — | `0` yazılır |

Ayrıca `0x20000028` RAM aynası ve `+0x08`, `+0x0C`, `+0x20` mandalları sıfırlanır. İşlem sonunda denetleyici reset edilir. Firmware dökümü alınmaz; PF üreten noktalar dışında kodun stok olduğu varsayılır.

## Kullanım

```bash
python3 pf1_pf3_patch.py inspect     # yalnızca okur, değişiklik yapmaz
python3 pf1_pf3_patch.py             # yama uygular + PF bayrağını temizler
python3 pf1_pf3_patch.py restore     # stok (orijinal) duruma geri döner
```

`inspect` üç siteyi, sağlama toplamını ve PF bayrağını okuyup durumunu basar (`ORIGINAL`, `ZERO`, `UNEXPECTED`, `UNREAD`). Argümansız çalıştırma yamalı değerleri yazar, geri okuyup doğrular ve reset eder; doğrulama başarısız olursa 5 çıkış koduyla biter. `restore` aynı adresleri stok değerlere geri yazar.

## İşlemden sonra

1. SWD kablosunu çıkarın.
2. Paketi güç döngüsüne alın.
3. Hücre voltajlarını ve sıcaklığı kontrol edin.
4. Tezgâh testi biter bitmez `restore` ile stok duruma dönün.
5. Bu yama açıkken paketi sahaya veya son kullanıcıya **vermeyin**.

---

# Gereksinimler (her iki araç)

Python 3 gerekir. Python paketlerini kurun:

```bash
python3 -m pip install -r requirements.txt
```

`requirements.txt` içinde `pyocd` vardır. Prob bağlantısı için ayrıca şunlardan biri yeterlidir:

- pyOCD. UID verilmezse takılı prob otomatik bulunur
- SEGGER J-Link Commander (`JLinkExe` veya `JLink.exe`). Commander yoksa OpenOCD’nin J-Link sürücüsü
- Atmel-ICE için pyOCD veya OpenOCD. OpenOCD, USB kimliği `03eb:2141` olan herhangi bir Atmel-ICE ile bağlanır

OpenOCD ve J-Link Commander pip ile gelmez. Kullandığınız proba göre sisteminize ayrıca kurulur. Her iki araçta da bağlantı önce normal, olmazsa reset hattı basılıyken denenir; SWD hızları 20, 50 ve 100 kHz’dir.

---

# English

Dyson Uzman Servis is an independent service center that provides affordable, customer-friendly solutions for all Dyson faults.

You can reach us at https://dysonuzmanservis.com and https://instagram.com/dysonuzmanservis.

This document covers two tools:

- **`pf_reset.py`** — standard flow. Clears only the stored PF flag; does not touch protection code. (This is the tool in the public repository.)
- **`pf1_pf3_patch.py`** — bench flow. Modifies the protection-producing code words in program memory. (Not published.)

---

# 1) pf_reset.py — standard PF flag reset

Prepared by: **@dysonuzmanservis**

`pf_reset.py` clears the stored permanent-failure (PF) flag and the RAM copy of that flag, then resets the controller. It does not touch program code. PF1 cell undervoltage protection and PF3 cell imbalance protection stay in place.

## Safety warning

A lithium-ion battery pack can cause fire, burns, toxic gas, and injury. The PF record is a fault latch. Running this tool cannot repair cell damage, undervoltage, imbalance, swelling, leakage, or a short circuit.

Do not use the tool if:

- The pack is swollen, cracked, punctured, or has been dropped
- There is electrolyte leakage, or a sweet or solvent smell
- The pack is hot, smoking, or has previously caught fire
- Cell voltages have not been measured and the cause of the fault is unknown
- The pack is not yours, or you are not authorized to work on it

If the physical fault is still present, the battery management system can write the protection again and the pack may still refuse to start. Clearing the flag does not make a faulty pack safe.

Do not create a short circuit while connecting SWD. When the operation finishes, disconnect the debug cable and power-cycle the pack. Use suitable eye and hand protection. Keep a working fire extinguisher nearby.

## What is cleared

| Record | Address | Action |
| --- | --- | --- |
| PF flag | `0x00017E00` | word `0` |

The controller is then reset. The protection code in program memory is left unchanged.

## Usage

```bash
python3 pf_reset.py                          # pyOCD, attached probe
python3 pf_reset.py -u SERIAL                # pyOCD, selected probe UID
python3 pf_reset.py --probe jlink            # attached SEGGER J-Link
python3 pf_reset.py --probe atmel-ice        # any Atmel-ICE
python3 pf_reset.py inspect --probe atmel-ice
```

`inspect` only reads. Running with no arguments clears the flag and resets the controller.

## After the operation

1. Disconnect the SWD cable.
2. Power-cycle the pack.
3. Check cell voltages and temperature.
4. If the pack enters protection again, the cell or pack fault is still present. Do not clear the flag again. Take the pack out of service.

---

# 2) pf1_pf3_patch.py — PF1 + PF3 patch (bench)

Prepared by: **@dysonuzmanservis**

`pf1_pf3_patch.py` modifies the PF-producing code words in program memory, writes a compensating checksum, then clears the PF flag and RAM latch and resets the controller.

## Safety warning

This tool **disables** two battery safety mechanisms: PF1 cell undervoltage protection and PF3 cell imbalance protection. With these off, a faulty or imbalanced cell no longer stops the pack; on lithium-ion packs this means over-discharge, overheating, swelling, and fire risk.

Do not use the tool if:

- The pack is swollen, cracked, punctured, or has been dropped
- There is electrolyte leakage, or a sweet or solvent smell
- The pack is hot, smoking, or has previously caught fire
- Cell voltages have not been measured and the cause of the fault is unknown
- PF2 has already been patched (the checksum would be wrong)

Use it only on your own bench, in an authorized and controlled environment. Never apply it to a pack that will leave for field use or an end user. Return to stock with `restore` as soon as the test is done. Keep a voltmeter, suitable protective equipment, and a working fire extinguisher on the bench.

This software is provided as is. **@dysonuzmanservis** is not responsible for pack damage, fire, injury, or data loss arising from use of the tool. The person who runs the tool accepts the risk.

## What changes

| Name | Address | Stock | Patched |
| --- | --- | --- | --- |
| pf3-direct | `0x00010AF4` | `0x2003D902` | `0x2000D902` |
| pf1 | `0x00010B08` | `0xBDFE2001` | `0xBDFE2000` |
| pf3-return | `0x00010B24` | `0xBDFE2003` | `0xBDFE2000` |
| checksum | `0x00017DFC` | `0xCB35F9F2` | `0xCB38F9F6` |
| PF flag | `0x00017E00` | — | set to `0` |

The RAM mirror at `0x20000028` and the latches at `+0x08`, `+0x0C`, `+0x20` are also zeroed. The controller is reset at the end. No firmware dump is taken; the code is assumed stock except at the PF-producing sites.

## Usage

```bash
python3 pf1_pf3_patch.py inspect     # read only, no changes
python3 pf1_pf3_patch.py             # apply patch + clear PF flag
python3 pf1_pf3_patch.py restore     # return to stock (original)
```

`inspect` reads the three sites, the checksum, and the PF flag and prints their state (`ORIGINAL`, `ZERO`, `UNEXPECTED`, `UNREAD`). Running with no arguments writes the patched values, reads them back to verify, and resets; it exits with code 5 if verification fails. `restore` writes the same addresses back to stock values.

## After the operation

1. Disconnect the SWD cable.
2. Power-cycle the pack.
3. Check cell voltages and temperature.
4. Return to stock with `restore` as soon as the bench test is done.
5. Do **not** hand the pack to the field or an end user with this patch applied.

---

# Requirements (both tools)

Python 3 is required. Install the Python packages:

```bash
python3 -m pip install -r requirements.txt
```

`requirements.txt` contains `pyocd`. One of these is also enough for the probe connection:

- pyOCD. If no UID is given, the attached probe is found automatically
- SEGGER J-Link Commander (`JLinkExe` or `JLink.exe`). If Commander is not installed, the OpenOCD J-Link driver is used
- For Atmel-ICE, pyOCD or OpenOCD. OpenOCD connects to any Atmel-ICE with USB ID `03eb:2141`

OpenOCD and J-Link Commander are not installed by pip. Install the one that matches your probe. In both tools the connection is tried normally first, then with the reset line held; SWD speeds are 20, 50, and 100 kHz.
