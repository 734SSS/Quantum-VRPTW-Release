# GitHub sürümü — hazırlık ve doğrulama raporu

Teslim tarihi: 4 Aralık 2026 (Europe/Istanbul). Bu görevde GitHub'a push yapılmadı, depo silinmedi ve GitHub hesabında değişiklik yapılmadı.

## 1. Hazırlanan bağımsız paket

Yeni kök: `Quantum-VRPTW_GITHUB_RELEASE`.

Yalnız `src/`, `data/`, `dashboard/`, `results/`, `scripts/`, `tests/` ve gerekli kök belgeleri bulunur. Geleneksel atama/sıralama QUBO, dinamik rota kurucusu, kayan pencere iyileştirmesi, greedy/exact/SA, QAOA, klasik global destroy-and-repair, OR-Tools ve bağımsız doğrulama korunmuştur. `SOURCE_MAP.csv` eski ve uyarlanmış kaynak hash'lerini ayrı gösterir; yeni uyarlamaların eski dosyalarla aynı byte olduğu iddia edilmez.

Eski araştırma arşivleri, inceleme paketi, numaralı sunum kopyaları, ZIP/PDF/XLSX, eski QPY/shot arşivi, ekran görüntüsü kopyaları, site-packages ve sanal ortam alınmadı. Deneme ortamı ve ayrıntılı hazırlık çıktıları bu paketin dışındadır.

## 2. Orijinal kaynakların koruma kontrolü

İki eski kökün bütün dosyaları çalışma öncesi ve sonrası SHA-256 ile karşılaştırıldı:

| Kaynak | Önce | Sonra | Değişen / eksilen / eklenen |
|---|---:|---:|---:|
| Orijinal araştırma projesi | 62.096 | 62.096 | 0 / 0 / 0 |
| Düzenlenmiş proje, mevcut panel ve ortamı dahil | 13.889 | 13.889 | 0 / 0 / 0 |

Toplam 75.985 dosya değişmedi. Kanıt: `results/checks/source_protection.json`. Eski .git geçmişi veya remote taşınmadı; yeni klasörde .git bulunmuyor.

## 3. Veri lisansı ve kaynak doğrulaması

Kullanılan dosyaların doğru yayını Dryad DOI **10.5061/dryad.6hdr7srbv** olarak belirlendi. Resmî Dryad API kaydında lisans **CC0-1.0**. Orijinal kaynak README'sinin SHA değeri Dryad'ın yayımladığı README digest'i ile eşleşti. Üç ham CSV, yazarın `New-benchmark-EVRPBTW-dataset` deposunun sabit `0e162c8acdd74876ba16ed83539e800e574de034` sürümünden ayrıca indirilerek yerel orijinallerle byte düzeyinde eşleşti.

Eski belgelerde bağlantı verilen ilişkili MIT lisanslı nominal veri deposu aynı müşteri pencerelerini içermiyor; onun lisansı bu dosyalara yanlış biçimde uygulanmadı. Doğru DOI, CC0 bildirimi, CSV hash'leri ve yeniden indirme komutu pakettedir. Temiz dört CSV yeniden üretilerek mevcut temiz dosyaların SHA değerlerinin aynısı elde edildi; hiçbir değer yuvarlanmadı veya değiştirilmedi.

**Açık kalan indirme kontrolü:** Dryad ZIP'inin doğrudan otomatik indirilmesi HTTP 403, API indirmesi HTTP 401 verdi. Bu ZIP'in indirildiği veya byte eşleşmesinin kanıtlandığı söylenmiyor. Lisans kaydı, kaynak README digest'i ve yazar deposundaki üç CSV eşleşmesi ayrı kanıtlardır. Yazar deposundan sabit sürümlü CSV indirme komutu başarıyla test edildi. Ayrıntı: `data/provenance.json` ve `data/LICENSE.md`.

**Kod lisansı:** Yazar/kurum adına bir yazılım lisansı seçilmedi. Bu nedenle köke otomatik LICENSE eklenmedi; proje kodu MIT veya başka bir açık kaynak lisanslı ilan edilmedi. Bu karar veri CC0 izninden ayrıdır. `LICENSE_STATUS.md` bunu açıklar.

## 4. Temiz ortam ve import kontrolü

Paketin dışında sıfırdan Python 3.13.15 ortamı oluşturuldu; requirements kuruldu ve `pip check` geçti. Doğrudan bağımlılıklar ve tam kilit dosyası ayrıdır. Modüllerin tamamı içe aktarıldı. OR-Tools 9.15.6755, Qiskit 2.6.2, Aer 0.18.4, Algorithms 0.4.0, Streamlit 1.68.0 kullanıldı. Ortam bilgisi kullanıcı adı veya mutlak kişisel yol içermeden `results/checks/environment.json` içinde verildi.

## 5. Çalıştırma kontrolleri

| Kontrol | Sonuç | Kapsam |
|---|---|---|
| Küçük gerçek QUBO | Geçti | 4 bit, 16 durum, exact ve SA aynı katsayılar; eski karar bağlamı ham CSV ile geçerli |
| QAOA / COBYLA | Geçti | Gerçek 4 bit, p=1, 12 değerlendirme; CPU Aer, donanım yok |
| Sonlu örneklemeli QAOA / SPSA | Geçti | p=2, eğitimde 128 shot, 12 değerlendirme; ayrı küçük smoke |
| Küçük Rolling Horizon | Geçti | 12 müşteri / 3 araç; exact matching, 12/12 ziyaret, geçerli; QUBO instantiation 0 bu exact motorda normal |
| Geleneksel atama | Geçti | 12 müşteri / 3 araç, 132 bit; 16/16 strict geçerli atama, tam zaman uygunluğu iddiası yok |
| Sıralama demosu | Geçti | 3 gerçek müşteri, 9 bit, 512 durum; zaman dışarıda doğrulanan hibrit model |
| Final ham veri denetimi | Geçti | 682,21918 km / 5 araç / 47 müşteri / 0 ihlal; 12 kontrol kategorisi |
| Pinned veri indirme | Geçti | Üç CSV SHA eşleşmesi |
| Streamlit açılışı | Geçti | Yeni sürüm loopback üzerinde açıldı; eski panel kullanılmadı |
| Gerçek arayüz düğmeleri | Geçti | Küçük QUBO ve bağımsız verify tarayıcıdan çalıştırıldı |

Yeni küçük QAOA/SA çıktıları tarihsel 626 kayıtla birleştirilmedi. Tam ve maliyetli optimizasyon deneyleri, tam OR-Tools arama bütçeleri ve global LNS denemeleri yeniden çalıştırılmadı. Bu modüllerin importları, matematiksel parçaları ve model kurulumları test edildi; eski en iyi kilometrenin yeni kısa smoke bütçelerinde yeniden bulunduğu iddia edilmiyor.

Sıralama demosunda minimum mesafeli sıra zaman açısından uygunsuzdur; altı permütasyondan yalnız biri zaman kontrolünü geçer. Bu durum gizlenmedi ve geçersiz mesafe başarılı filo sonucu sayılmadı. Bu, beklenen model sınırlamasıdır; paket/import arızası değildir.

## 6. Birim ve matematik testleri

**20 testin tamamı geçti.** İçerik: orijinal/temiz eşleşme; kayıpsız yeniden üretim; kapasite, eksik müşteri ve backhaul hatalarının yakalanması; 37.001 slack değerinin tam temsili; 12 gerçek QUBO'da 88.008 QUBO–Ising durumu; optimum seçimlerin gerçek rota bağlamları; one-hot/kapasite/enerji bileşenleri; 512 sıralama durumu; tam zaman eşitlik kodlaması; aynı havuzda greedy/exact/SA; QAOA statevector kontrolü; 7 isteğe bağlı OR-Tools aracı ve 0 sabit araç maliyeti; dokuz UI sayfası; gerçek düğmeler ve hata durumunda yeşil başarı çıkmaması.

Streamlit AppTest bağlam uyarısı, Qiskit metin çizicisinde UTF-8 seçimi ve OR-Tools SWIG deprecation uyarıları hata olarak gizlenmedi; özet kaydında belirtilir. Test başarısızlığı yok. Küçük sonuçlar tarihsel performans benchmark'ı değildir.

## 7. Bağımsız taşınabilirlik ve çevrimdışı kontrol

Paket başka konuma kopyalandı. Temiz bir Python sürecinde iki eski köke **ve hazırlanan asıl sürüm köküne** dosya erişimi engellendi; dış ağ bağlantıları da engellendi. Taşınmış kopyadan final verify, küçük QUBO, QAOA ve dashboard açılışı geçti. Böylece eski klasörlerin veya kullanıcıya özel mutlak yolların gizli çalışma bağımlılığı olmadığı sınandı. Sonuç: `results/checks/relocation.json`.

## 8. GitHub öncesi güvenlik ve dosya listesi

Gerçek token/anahtar, e-posta ve kişisel kullanıcı yolu bulunmadı. İlk kaba taramadaki matris çarpımı ifadesi ile genel yol regex'i yanlış pozitifleri, Python string/comment ayrımı ve daha somut yol deseniyle düzeltildi; dedektörün gerçek dummy e-posta, anahtar ve kullanıcı yolu yakalama kontrolleri de geçti. Özel çıktıların kendisi pakete eklenmedi.

Git adayları, yalnız bu paket üzerinde ve paket dışındaki geçici yeni Git index'iyle listelendi. Yeni klasöre .git, commit geçmişi veya remote yazılmadı. Her dosyanın listesi `UPLOAD_FILE_LIST.txt`; yeni sürüm hash'leri `RELEASE_MANIFEST.json`; güvenlik ve boyut özeti `results/checks/release_audit.json` içindedir. Denetim scripti herhangi bir ağ/GitHub işlemi yapmaz.

## 9. Teslim ve kullanım

İngilizce README kurulum, örnek komutlar, kaynak veri, matematik, deney kapsamları, başarısız kayıtların ayrımı ve sınırlamaları içerir. Windows için KURULUM.bat ve BASLAT.bat hazırdır. Kurulum sonrası included-data komutları internet gerektirmez; ilk paket kurulumu ve opsiyonel yeniden indirme internet ister.

**GitHub'a seçilecek kök yalnız `Quantum-VRPTW_GITHUB_RELEASE` olmalıdır.** Orijinal araştırma klasörleri, düzenlenmiş büyük teslim klasörü ve hazırlık/test ortamı yüklenmemelidir. Yazılım lisansı kararı gerekiyorsa yayımlamadan önce ayrıca verilmelidir; bu görev otomatik lisans seçimi veya push içermez.

Final planın üreticisi klasik global destroy-and-repair'dir. Kazanan RH çağrısı 0; QAOA simülatördedir ve klasik üstünlük göstermemiştir. Küresel optimum veya kuantum üstünlüğü iddiası yoktur.

## 10. Paket boyutu ve dosya yapısı

Yüklenecek dosya sayısı: **179**. Dosya içeriklerinin toplamı: **1,043,807 byte** (yaklaşık 0.995 MiB).

| Bölüm | Dosya sayısı | Byte |
|---|---:|---:|
| src/ | 55 | 182,675 |
| data/ | 73 | 301,796 |
| dashboard/ | 7 | 45,343 |
| results/ | 25 | 399,402 |
| scripts/ | 5 | 6,960 |
| tests/ | 1 | 11,350 |

En büyük dosya: `results/summary/qaoa_records.csv` — 246.138 byte. 1 MiB üzerinde dosya yoktur. Tam yol listesi `UPLOAD_FILE_LIST.txt`; bütün sürüm hash’leri `RELEASE_MANIFEST.json` içindedir. Yeni klasörde .git veya remote bulunmaz.
