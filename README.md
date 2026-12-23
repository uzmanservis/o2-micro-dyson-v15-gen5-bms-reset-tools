Dyson Uzman Servis, tüm dyson arızalarında en uygun fiyatlı ve müşteri dostu çözümlerle hizmet veren bağımsız bir servis merkezidir.

https://dysonuzmanservis.com ve https://instagram.com/dysonuzmanservis adresinden bize ulaşabilirsiniz.

O2Micro chip'li batarya paketlerinin "Permanent Failure" flag'lerini kaldırarak cihazların çalışmasını sağlayan bu yazılım tarafımızca geliştirilmiştir ve dünyada ilk kez açık kaynaklı olarak paylaşılmıştır.

---

# PF bayrak sıfırlama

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

Bu yazılım olduğu gibi sunulur. **@dysonuzmanservis**, aracın kullanımından doğan paket hasarı, yangın, yaralanma veya veri kaybından sorumlu değildir. Aracı çalıştıran kişi riski kendisi kabul eder.

## Ne silinir

| Kayıt | Adres | İşlem |
| --- | --- | --- |
| PF bayrağı | `0x00017E00` | kelime `0` |

Ardından denetleyici resetlenir. Program belleğindeki koruma kodu değiştirilmez.

## Gereksinimler

Python 3 gerekir. Python paketlerini kurun:

```bash
python3 -m pip install -r requirements.txt
```

`requirements.txt` içinde `pyocd` vardır. Prob bağlantısı için ayrıca şunlardan biri yeterlidir:

- pyOCD. UID verilmezse takılı prob otomatik bulunur
- SEGGER J-Link Commander (`JLinkExe` veya `JLink.exe`). Commander yoksa OpenOCD’nin J-Link sürücüsü
- Atmel-ICE için pyOCD veya OpenOCD. OpenOCD, USB kimliği `03eb:2141` olan herhangi bir Atmel-ICE ile bağlanır

OpenOCD ve J-Link Commander pip ile gelmez. Kullandığınız proba göre sisteminize ayrıca kurulur.

## Kullanım

```bash
python3 pf_reset.py                          # pyOCD, takılı prob
python3 pf_reset.py -u SERIAL                # pyOCD, seçilen prob UID
python3 pf_reset.py --probe jlink            # takılı olan SEGGER J-Link
python3 pf_reset.py --probe jlink -u 59401234
python3 pf_reset.py --probe atmel-ice        # herhangi bir Atmel-ICE
python3 pf_reset.py inspect --probe atmel-ice
```

`inspect` yalnızca okur. Argümansız çalıştırma bayrağı siler ve denetleyiciyi resetler.

Birden fazla J-Link veya Atmel-ICE takılıysa `-u` ile seri numarası verin. J-Link Commander yolu aygıt adı olarak `Cortex-M0` kullanır. Farklı bir ad için `--device` verin.

Bağlantı önce normal, olmazsa reset hattı basılıyken denenir. SWD hızları 20, 50 ve 100 kHz’dir.

## İşlemden sonra

1. SWD kablosunu çıkarın.
2. Paketi güç döngüsüne alın.
3. Hücre voltajlarını ve sıcaklığı kontrol edin.
4. Paket yeniden korumaya geçerse hücre veya paket arızası duruyordur. Bayrağı tekrar silmeyin. Paketi servis dışına alın.

---

# English

Dyson Uzman Servis is an independent service center that provides affordable, customer-friendly solutions for all Dyson faults.

You can reach us at https://dysonuzmanservis.com and https://instagram.com/dysonuzmanservis.

This software, which clears the "Permanent Failure" flags on battery packs with an O2Micro chip so the devices can run again, was developed by us and is shared as open source for the first time worldwide.

---

# PF flag reset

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

This software is provided as is. **@dysonuzmanservis** is not responsible for pack damage, fire, injury, or data loss arising from use of the tool. The person who runs the tool accepts the risk.

## What is cleared

| Record | Address | Action |
| --- | --- | --- |
| PF flag | `0x00017E00` | word `0` |

The controller is then reset. The protection code in program memory is left unchanged.

## Requirements

Python 3 is required. Install the Python packages:

```bash
python3 -m pip install -r requirements.txt
```

`requirements.txt` contains `pyocd`. One of these is also enough for the probe connection:

- pyOCD. If no UID is given, the attached probe is found automatically
- SEGGER J-Link Commander (`JLinkExe` or `JLink.exe`). If Commander is not installed, the OpenOCD J-Link driver is used
- For Atmel-ICE, pyOCD or OpenOCD. OpenOCD connects to any Atmel-ICE with USB ID `03eb:2141`

OpenOCD and J-Link Commander are not installed by pip. Install the one that matches your probe.

## Usage

```bash
python3 pf_reset.py                          # pyOCD, attached probe
python3 pf_reset.py -u SERIAL                # pyOCD, selected probe UID
python3 pf_reset.py --probe jlink            # attached SEGGER J-Link
python3 pf_reset.py --probe jlink -u 59401234
python3 pf_reset.py --probe atmel-ice        # any Atmel-ICE
python3 pf_reset.py inspect --probe atmel-ice
```

`inspect` only reads. Running with no arguments clears the flag and resets the controller.

If more than one J-Link or Atmel-ICE is attached, pass the serial number with `-u`. The J-Link Commander path uses `Cortex-M0` as the device name. Pass `--device` for a different name.

The connection is tried normally first, then with the reset line held. SWD speeds are 20, 50, and 100 kHz.

## After the operation

1. Disconnect the SWD cable.
2. Power-cycle the pack.
3. Check cell voltages and temperature.
4. If the pack enters protection again, the cell or pack fault is still present. Do not clear the flag again. Take the pack out of service.
