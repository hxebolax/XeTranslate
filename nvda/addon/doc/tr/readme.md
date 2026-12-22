# XeTranslate: NVDA için çevrimdışı anlık çevirici

Yazar: Héctor J. Benítez Corredera. Lisans: GPL sürüm 2 veya sonrası.
Proje sayfası ve kaynak kodu: <https://github.com/hxebolax/XeTranslate>

Türkçe çeviri: Umut KORKMAZ.

XeTranslate, NVDA’nın seslendirdiği her şeyi gerçek zamanlı olarak ve İnternet bağlantısı olmadan çevirir: menüler, iletişim kutuları, web sayfaları, belgeler, oyun veya herhangi bir uygulamanın iletileri. Çeviriyi, altı aileden nöral ağ modelleriyle 200’den fazla dil için kendi bilgisayarınızda çalışan 64 bit yerel bir çekirdek (XeTranslate.dll) yapar. **Metin asla bilgisayardan çıkmaz.**

Konuşmanın yanı sıra seçimi, panoyu, yazdıklarınızı, dosyaların ve klasörlerin tamamını (PDF ve görüntüler dahil), web sayfalarının tamamını ve NVDA’nın okuyamadığı ekran metnini (Windows metin tanıma ile) çevirir ve çevrimdışı sözlüklere bakar.

## Gereksinimler

* 64 bit Windows 10 veya 11.
* 64 bit NVDA 2026.1 veya 2027.1.
* Modeller için disk alanı, aileye göre: Firefox, model başına 10 ile 45 MB; Argos, yaklaşık 80 ile 100 MB; OPUS-MT ve HPLT, yaklaşık 260 ile 300 MB; çok dilli NLLB-200 yaklaşık 600 MB, M2M-100 yaklaşık 470 MB. FreeDict sözlükleri sıkıştırılmış olarak indirilir (çoğu 1 MB’tan az; en büyüğü yaklaşık 35 MB) ve kurulduktan sonra oldukça fazla yer kaplar (İngilizce-İspanyolca, yaklaşık 20 MB).
* Bellek: yüklü her Firefox modeli için yaklaşık 40 MB; her OPUS-MT, Argos veya HPLT modeli için yaklaşık 100 MB; NLLB-200 için yaklaşık 650 MB, M2M-100 için 500 MB. Kullanılmayan modeller 15 dakika sonra kendiliğinden bellekten boşaltılır (ayarlanabilir).
* İnternet bağlantısı yalnızca modelleri ve sözlükleri indirmek için gerekir.
* Metin tanıma (OCR) için: Windows’ta yüklü bir OCR dili (Windows Ayarları, Saat ve dil, Dil).

## Neler içerir

* NVDA’yı engellemeden NVDA konuşmasının anlık çevirisi.
* Birlikte kullanılabilen altı model ailesi:
  * **Firefox Translations** (Mozilla): yaklaşık 120 model (59 dilde 115 çift), hepsi İngilizce ile. En hızlı ve en hafif olanlar; anlık çeviri için önerilir. Mozilla’nın yayımladığı yeni diller katalog güncellendiğinde kendiliğinden görünür.
  * **OPUS-MT** (Helsinki Üniversitesi): yaklaşık 1000 iki dilli model (97 dilde 600’den fazla çift, çoğu İngilizceden geçmeden) ve ayrıca bir dilden bütün bir dil ailesine (örneğin İngilizce → Roman dilleri) ya da bir aileden İngilizceye çeviren yaklaşık 550 **grup modeli**.
  * **Argos Translate**: 50 dilde 100 çift, hepsi İngilizce ile.
  * **HPLT** (Avrupa High Performance Language Technologies projesi): yaklaşık 260 model (52 dilde 101 çift), çoğu az kaynaklı diller için (İrlandaca, Baskça, Maltaca...).
  * **NLLB-200** (Meta): 200 dil için tek bir model; İngilizceden geçmeden her çift arasında doğrudan çeviri. Ticari olmayan lisans.
  * **M2M-100** (Meta): 100 dil için tek bir model; bunlar arasında da doğrudan çeviri. MIT lisansı.

  Katalogda toplam 2000’den fazla model vardır. Rakamlar Aralık 2026 kataloğuna aittir ve sağlayıcılar yeni modeller yayımladıkça değişir.
* Zincirleme yollar: doğrudan bir model yoksa çeviri İngilizce üzerinden yapılır (örneğin Fransızca → İngilizce → İspanyolca). Çok dilli bir model yüklüyse, iki modeli zincirlemek yerine onunla doğrudan çeviri tercih edilir.
* Karışık metinlerde cümle cümle de dahil olmak üzere otomatik dil algılama ve isteğe bağlı 176 dilli bir algılayıcı.
* Onay kutulu, filtreli, duraklatılabilen, sürdürülebilen ve iptal edilebilen toplu indirmeler, doğrulama, dışa ve içe aktarma özellikli model yöneticisi.
* Seçimin ve panonun çevirisi; isteğe bağlı olarak özgün metnin yanında bir iletişim kutusunda gösterilir ve kopyalanır.
* **İki dilli kip**: önce özgün metni, sonra çeviriyi söyler; dil öğrenmek veya çeviriyi denetlemek için.
* Son çevirinin **alternatifleri** ve **daha yüksek kaliteyle yeniden çevirme**, ayrıca bir çeviri kuşkulu göründüğünde isteğe bağlı sesli uyarı.
* Nesne sunucusundaki nesnenin, pencerenin veya tüm ekranın **metin tanıması (OCR) ve çevirisi**, ayrıca pencerede beliren yeni metni çeviren bir **oyun kipi**.
* Tek tek sözcüklere bakmak için **çevrimdışı iki dilli sözlükler** (FreeDict).
* Başlıkları ve listeleri koruyarak **tarama kipindeki sayfanın tamamının çevirisi**.
* Son çevirilerin aramalı **geçmişi** ve son çeviriyi kopyalama komutu.
* Dil filtresi (bazı dilleri asla çevirmemek veya yalnızca bazılarını çevirmek) ve yalnızca iletileri ve bildirimleri çevirme seçeneği.
* «Çevrilecek metin yaz»: kendi dilinizde yazın, hedef dili seçin; çeviri bulunduğunuz alana (sohbet, e-posta, form) yapıştırılır.
* İlerleme ve iptal seçeneğiyle, biçimi koruyarak **dosyaların tamamının çevirisi**: EPUB ve FB2 kitapları, Word, OpenDocument, RTF, PowerPoint, Excel, web sayfaları, altyazılar, yerelleştirme dosyaları (programlama değişkenlerine dokunmadan) ve daha fazlası (67 uzantı), harici program olmadan. Ayrıca **PDF** (metinli veya taranmış), metin içeren **görüntüler**, **klasörlerin tamamı** ve özgün metin ile çevirinin **karşılaştırması**.
* **Uzun metin çevirme**: bir metni yazın, yapıştırın veya açın, ilerlemeyi izleyerek çevirin ve çeviriyi biçimli kaydedin (Word, OpenDocument, RTF, HTML, EPUB, Markdown veya düz metin).
* Her an için sesler (etkinleştirme, komut katmanı, indirmeler, hatalar, uzun çeviri, OCR yakalaması...), hepsi telifsiz (CC0).
* Uygulamaya göre profiller, sabit terimler sözlükçesi (cümlelerin içinde korunan terimler dahil), liste yapılandırması ve yapılandırmayı dışa ve içe aktarma.
* Oturumlar arasında korunan uygulamaya göre çeviri belleği ve kullanılmayan modellerin bellekten otomatik boşaltılması.
* Tüm seçeneklerde **Control+H** ile yardım.
* İspanyolca, İngilizce ve Türkçe arayüz ve kılavuz; başka dillere çevrilebilir.

## 1.1.2 sürümündeki yenilikler

* **Türkçe**: Umut KORKMAZ sayesinde Türkçe arayüz ve kılavuz.
* **Kilit ekranı**: Windows kilitliyken hiçbir şey çevrilmez ve kaydedilmez (ne geçmişe ne çeviri belleğine). AAyoubelbakhti’nin katkısı.
* **NVDA konuşma kipleri**: konuşma kapalıyken veya bip kipindeyken boşuna çeviri yapılmaz (bip de zamanında çalar); isteğe bağlı kipte konuşan komutlar sessiz kalmak yerine çeviriyi söyler.
* **Çeviri belleği**: sonucu etkileyen seçenekler (hedef dili koru, karışık diller, eşik, dil filtresi veya varsayılan dil) değiştirildiğinde diske kaydedilen kopya da silinir.
* 1.1.1 sürümü, dil listelerinde “*” adlı bir dilin görünmesini ve yöneticinin NLLB-200 ile M2M-100’ü varyant olarak göstermemesini düzeltti.

## 1.1 sürümündeki yenilikler

* **Üç yeni model ailesi**: HPLT, NLLB-200 ve M2M-100, ayrıca OPUS-MT grup modelleri. NLLB-200 veya M2M-100 ile dilleri arasındaki her çifti İngilizceden geçmeden doğrudan çevirirsiniz.
* **Sekmelere ayrılmış seçenekler**: Genel, Anlık çeviri, Algılama ve süreler, Sesler, Araçlar, Motor ve bellek, İndirmeler ve güncellemeler, Profiller ve yedek.
* **İki dilli kip**, **alternatifler**, **daha yüksek kaliteyle yeniden çevirme** ve **kuşkulu çeviri uyarısı**.
* Nesne sunucusundaki nesnenin, pencerenin veya ekranın **metin tanıması (OCR) ve çevirisi**, **oyun kipi**.
* FreeDict **çevrimdışı sözlükleri**.
* **Tarama kipindeki sayfanın tamamının çevirisi**.
* Çeviri **geçmişi** ve **son çeviriyi kopyalama** komutu.
* **Dil filtresi** ve **yalnızca iletileri ve bildirimleri çevirme**.
* **Dosya çevirisi**: PDF (metinli veya taranmış), görüntüler, klasörlerin tamamı ve özgün metin ile çevirinin karşılaştırması. Program çeviri dosyalarında (.po ve diğerleri) yer tutucular, erişim tuşları ve çoğul biçimler korunur.
* Oturumlar arasında **uygulamaya göre çeviri belleği** ve **kullanılmayan modellerin bellekten boşaltılması**.
* **Sözlükçe**: cümlelerin içinde korunan terimler.
* **Yapılandırmayı dışa ve içe aktarma** ve **kaldırırken tüm izleri silme** seçeneği.
* Her an için **telifsiz yeni sesler**; bir komuttan sonra komut katmanından çıkarken de ses çalar.
* CTranslate2 4.9.4 ile güncellenmiş çekirdek, dil tablosunda 78 dil daha ve herhangi bir metni çevirirken programlama yer tutucularının korunması.

## İlk adımlar

1. **Tuşlarınızı atayın.** XeTranslate, NVDA ve diğer eklentilerle çakışmaması için hiçbir tuş ataması olmadan gelir. NVDA menüsü, Araçlar, XeTranslate, “Tuş ata (girdi hareketleri)” yolunu izleyin ve en azından “Anlık çeviriyi açar veya kapatır” ile “XeTranslate komut katmanı” komutlarına tuş atayın. “Tuş atama” bölümü bunun nasıl yapılacağını anlatır. O zamana kadar her şey menüden yapılabilir.
2. **Bir model indirin.** NVDA menüsü, Araçlar, XeTranslate, Model yöneticisi. Firefox’un “İngilizce → İspanyolca” modelini (veya ihtiyacınız olan dil çiftini) ve “Dil algılama (176 dil)” öğesini **Aralık** tuşuyla işaretleyin, ardından **İşaretlileri indir** (Alt+D) düğmesine basın. Çalışmaya devam edebilirsiniz: bittiğinde NVDA haber verir.
3. **Çeviriyi etkinleştirin**: atadığınız tuşla veya Araçlar menüsü, XeTranslate, “Anlık çeviriyi aç veya kapat” yoluyla. Etkinleştirme sesini ve “Anlık çeviri etkin” iletisini duyarsınız.

## Eklenti menüsü

NVDA menüsü (NVDA+N), Araçlar, XeTranslate:

* **Anlık çeviriyi etkinleştir veya devre dışı bırak.**
* **Çevrilecek metin yaz...**: bir metin yazıp odaklanmış alana çevrilmiş olarak yapıştırmak için iletişim kutusunu açar («Çevrilecek metin yaz» bölümü).
* **Dosya çevir...**: bir dosyanın tamamını başka bir dile çevirir («Dosya çevirme» bölümü).
* **Uzun metin çevir...**: bir metni yazın, yapıştırın veya açın, çevirin ve biçimli kaydedin («Uzun metin çevirme» bölümü).
* **Çeviri geçmişi...** («Geçmiş» bölümü).
* **Model yöneticisi...**
* **Çevrimdışı sözlükler...** («Çevrimdışı sözlükler» bölümü).
* **Seçenekler...**: NVDA seçeneklerinde XeTranslate kategorisini açar.
* **Tuş ata (girdi hareketleri)...**: NVDA’nın Girdi hareketleri iletişim kutusunu açar.
* **Güncellemeleri denetle...**: eklentinin yeni bir sürümü ve yeni çeviriler veya kılavuzlar olup olmadığını denetler («Güncellemeler» bölümü).
* **Belgeler**: bu kılavuz.
* **Çalışmamı beğendiyseniz bana bir kahve ısmarlayın**: yazarın bağış sayfasını tarayıcıda açar.
* **XeTranslate hakkında...**: sürüm, yazar, lisans, bileşenler ve model lisansları.

## Tuş atama

1. Araçlar, XeTranslate, «Tuş ata (girdi hareketleri)» veya NVDA menüsü, Tercihler, Girdi hareketleri’ni açın.
2. **Filtrele** alanına «XeTranslate» yazın. «XeTranslate (anlık çevirici)» kategorisi görünür.
3. Bir komut seçin, **Ekle**’ye basın ve istediğiniz tuş birleşimine basın. NVDA sorarsa klavye düzenini onaylayın.
4. Kaydetmek için **Tamam**’a basın.

Önerilen birleşimler, standart NVDA’da boş olanlar (başka bir eklentinin kullanmadığını denetleyin):

* Çeviriyi etkinleştirmek veya devre dışı bırakmak için NVDA+Control+Shift+T.
* Komut katmanı için NVDA+Control+Shift+X.

Kullanılabilir komutlar (hiçbirinin varsayılan tuşu yoktur):

* **Anlık çeviriyi etkinleştirir veya devre dışı bırakır.**
* **XeTranslate komut katmanı**: bastıktan sonra açılış sesini duyarsınız; ardından bir harfe basın (liste aşağıda).
* **Sonraki yüklü kaynak dile geçer** («Otomatik» dahil).
* **Sonraki yüklü hedef dile geçer.**
* **Kaynak ve hedef dilleri değiştirir.**
* **Çevrilmeden önceki son özgün metni tekrarlar.**
* **Son çeviriyi tekrarlar.**
* **Seçili metni çevirir.**
* **Panodaki metni çevirir.**
* **Model yöneticisini açar.**
* **Seçenekleri açar.**
* **Çevirinin durumunu**, dilleri ve kullanılan modeli bildirir.
* **Geçerli uygulama için çeviri kipini değiştirir**: genel yapılandırmaya göre, her zaman veya asla.
* **Son özgün metnin dilini algılar.**
* **Kendi dilinizde bir metin yazar ve odaklanmış alana çevrilmiş olarak yapıştırır.**
* **Bir dosyanın tamamını (kitaplar, belgeler, altyazılar...) başka bir dile çevirir.**
* **Uzun bir metni yazmak veya yapıştırmak, çevirmek ve biçimli kaydetmek için iletişim kutusunu açar.**
* **İki dilli kipi açar veya kapatır.**
* **Son çeviriyi panoya kopyalar.**
* **Çeviri geçmişini gösterir.**
* **Son metnin diğer olası çevirilerini gösterir.**
* **Son metni daha yüksek kaliteyle yeniden çevirir.**
* **Nesne sunucusundaki nesnenin metnini tanır (OCR) ve çevirir**; aynısı **geçerli pencere** ve **tüm ekran** için de vardır.
* **Oyun kipini açar veya kapatır.**
* **Seçili sözcüğü veya inceleme imlecindeki sözcüğü çevrimdışı sözlükte arar.**
* **Tarama kipindeki sayfanın tamamını çevirir.**
* **Çevrimdışı sözlük yöneticisini açar.**
* **Komut katmanının tuşlarını gösterir.**

### Komut katmanı

Katmana bir tuş atarsanız her komut için ayrı bir tuşa gerek kalmaz. Katman tuşuna, ardından şunlara basın:

* **T**: çeviriyi etkinleştir veya devre dışı bırak.
* **O**: sonraki yüklü kaynak dil. **D**: sonraki yüklü hedef dil.
* **I**: kaynak ve hedefi değiştir.
* **R**: son özgün metni tekrarla. **U**: son çeviriyi tekrarla.
* **S**: seçimi çevir. **C**: panoyu çevir.
* **M**: model yöneticisi. **A**: seçenekler.
* **E**: durum, diller ve kullanılan model.
* **P**: geçerli uygulamanın kipi (genel, her zaman çevir veya asla çevirme).
* **L**: son özgün metnin dilini algıla.
* **W**: çevrilecek metin yaz.
* **F**: dosya çevir.
* **X**: uzun metin çevir.
* **B**: iki dilli kip. **K**: son çeviriyi kopyala. **Y**: geçmiş.
* **N**: son çevirinin alternatifleri. **Q**: daha yüksek kaliteyle yeniden çevir.
* **G**: nesne sunucusundaki nesnenin OCR’si ve çevirisi. **V**: pencerenin. **Z**: tüm ekranın. **J**: oyun kipi.
* **1**: sözcüğü sözlükte ara. **2**: sayfanın tamamını çevir. **3**: sözlük yöneticisi.
* **H**: katman yardımı: satır başına bir tuş içeren, oklarla veya liste öğeleriyle gezilebilen bir pencere.

Başka herhangi bir tuş kapanış sesiyle katmandan çıkar; katman tuşuna yeniden basmak da onu kapatır.

## Seçimi ve panoyu çevirme

«Seçili metni çevirir» (katmanın S harfi) ve «Panodaki metni çevirir» (C harfi) komutlarıyla XeTranslate «Çevriliyor...» der, ardından çeviriyi söyler. Metin uzunsa ve sürerse, bitene kadar yumuşak bir ses tekrarlanır (seçeneklerden kapatılabilir). Bu çeviriler seçeneklerdeki kaynak ve hedef dilleri kullanır.

Seçenekler, «Araçlar» sekmesinde ayrıca şunları seçebilirsiniz:

* **Seçimin** ve **panonun çevirisini bir iletişim kutusunda göster**: yalnızca söylemek yerine, oklarla gezebileceğiniz salt okunur alanlarda **özgün metin** ve **çeviri** ile bir iletişim kutusu açılır. Özgün metni başka bir dile çevirmek için **Hedef dil** ve **Yeniden çevir**, ayrıca **Çeviriyi kopyala**, **Özgün metni kopyala** ve **Kapat** (veya Escape) de vardır.
* **Çeviriyi panoya da kopyala**: çeviriyi istediğiniz yere yapıştırmaya hazır olarak panoya bırakır.

## Çevrilecek metin yaz

İyi bilmediğiniz bir dilde yazmak için, örneğin İngilizce bir sohbette:

1. Yazmak istediğiniz alana gidin (sohbetin ileti kutusu, bir e-posta, bir form).
2. «Kendi dilinizde bir metin yazar ve odaklanmış alana çevrilmiş olarak yapıştırır» komutuna atadığınız tuşa, katmanın W harfine basın veya Araçlar, XeTranslate, «Çevrilecek metin yaz...» seçeneğini kullanın.
3. **Yazmak istediğiniz metin** alanına kendi dilinizde yazın. Enter yeni bir satır ekler.
4. **Kaynak dili** denetleyin (Otomatik algılar) ve **Hedef dili** seçin. Bir sonraki sefer için hatırlanır; ilk seferde yüklüyse İngilizce önerilir.
5. Göndermeden önce çeviriyi gözden geçirmek isterseniz **Çeviriyi göster**’e basın: **Çeviri önizlemesi** alanında görünür ve NVDA okur.
6. **Tamam (çevir ve yapıştır)** veya Control+Enter’a basın. İletişim kutusu kapanır, odak alana döner ve çeviri oraya yapıştırılır. Sonra yalnızca göndermeniz gerekir.

Ayrıntılar:

* XeTranslate yapıştırmak için sizin yapacağınız gibi panoyu ve Control+V’yi kullanır. «Yazılan metin yapıştırıldıktan sonra panoyu geri yükle» seçeneğiyle (varsayılan olarak açık) panoda daha önce olanı, metinse, geri bırakır.
* Odak bir metin alanında değilse veya ona geri dönülemezse hiçbir şey yapıştırılmaz: çeviri panoda kalır ve NVDA bunu bildirir.
* Bu çeviri, zaten hedef dilde olduğunu düşünse bile yazılanı her zaman çevirir.
* Yazdığınız dilden hedef dile bir model gerekir: doğrudan (örneğin İspanyolca → İngilizce), İngilizce üzerinden veya iki dili de içeren çok dilli bir model (NLLB-200 veya M2M-100).

## Dosya çevirme

Bir dosyanın tamamını başka bir dile çevirir ve yapısı ve biçimiyle aynı biçimde yeni bir dosya oluşturur: stiller, başlıklar, tablolar, görüntüler, altyazı zamanlamaları, yerelleştirme dosyalarının anahtarları... Özgün dosya asla değiştirilmez.

1. Araçlar, XeTranslate, «Dosya çevir...» seçeneğini açın ya da katmanın F harfini veya atadığınız tuşu kullanın.
2. **Neyi çevireceksiniz** (Alt+N) alanında «Tek bir dosya» veya «Bir klasördeki tüm dosyalar» seçeneğini seçin.
3. **Çevirmek istediğiniz dosya veya klasör** alanına yolu yazın ya da **Gözat**’a (Alt+G) basın.
4. **Kaynak dili** («Otomatik», belgenin tamamından bir örnekle algılar) ve **Hedef dili** seçin. Bir sonraki sefer için hatırlanır.
5. **Çeviriyi şuraya kaydet**, özgün dosyanın yanında parantez içinde dil koduyla aynı adı önerir, örneğin «roman (en).epub» (bir klasörle «Klasör (en)»). **Hedefi değiştir** (Alt+Ğ) ile değiştirebilirsiniz.
6. Çeviriyi cümle cümle gözden geçirmek isterseniz **Özgün metin ile çevirinin bir karşılaştırmasını da oluştur** (Alt+M) seçeneğini işaretleyin: ayrıca «roman (en) (comparación).html» kaydedilir; her özgün parçanın yanında çevirisinin bulunduğu, NVDA’nın tablo komutlarıyla (Control+Alt+oklar) gezilebilen bir tablo.
7. **Çevir**’e (Alt+Ç) basın.

Çeviri sırasında:

* **İlerleme** çubuğu ve **Durum** alanı yüzdeyi, kaç parçanın çevrildiğini ve yaklaşık ne kadar kaldığını söyler.
* **Çeviriyi iptal et** (Alt+İ) onu hemen durdurur. Yarım kalmış hiçbir dosya kaydedilmez.
* İletişim kutusunu kapatıp çalışmaya devam edebilirsiniz, başka bir pencerede anlık çeviriyle bile: bittiğinde NVDA haber verir. İletişim kutusunu yeniden açtığınızda ilerlemeyi görürsünüz. Durum komutu (E harfi) da bunu söyler.
* Bittiğinde **Çevrilen dosyayı aç** (Alt+A; bir klasörle **Çevrilen klasörü aç**) ve **Klasörü aç** (Alt+L) sizi sonuca götürür.

Bir klasörle, klasördeki ve alt klasörlerindeki tüm desteklenen dosyalar hedef klasörde aynı yapıyla birbiri ardına çevrilir; durum hangi dosyanın çevrildiğini («Dosya 3 / 12») ve sonunda kaçının çevrildiğini ve hangilerinin hata verdiğini söyler.

Tekrarlanan parçalar (altyazılarda ve elektronik tablolarda çok sık) yalnızca bir kez çevrilir. Örnek olarak, i9-12900K işlemcide yaklaşık 250 sayfalık bir kitap yaklaşık 5 dakika, 60.000 karakterlik bir öykü yaklaşık 14 saniye sürer.

### Desteklenen biçimler

Hepsi harici program olmadan (iletişim kutusundaki **Desteklenen biçimler** düğmesi hepsini listeler):

* Kitaplar: EPUB (.epub) ve FictionBook (.fb2).
* Belgeler: Word (.docx, .docm, .dotx, .dotm), OpenDocument (.odt, .ott ve düz .fodt, .fods, .fodp), RTF (.rtf), metin (.txt, .text, .nfo), Markdown (.md, .markdown) ve PDF (.pdf).
* Metin içeren görüntüler (.png, .jpg, .jpeg, .bmp, .gif, .tif, .tiff), Windows metin tanıma ile.
* Sunular ve tablolar: PowerPoint (.pptx, .pptm, .ppsx, .potx), Excel (.xlsx, .xlsm, .xltx), OpenDocument (.ods, .odp), CSV (.csv) ve TSV (.tsv, .tab).
* Web: HTML (.html, .htm, .xhtml, .xht, .shtml), SVG (.svg) ve XML (.xml, örneğin Android’in strings.xml dosyaları).
* Altyazılar ve şarkı sözleri: SubRip (.srt), WebVTT (.vtt), YouTube (.sbv), ASS/SSA (.ass, .ssa), MicroDVD (.sub) ve LRC (.lrc).
* Yerelleştirme: gettext (.po, .pot), XLIFF (.xliff, .xlf), Qt Linguist (.ts), .NET (.resx), Java (.properties), Apple (.strings), JSON (.json) ve YAML (.yaml, .yml).

Her durumda neyin çevrildiği:

* EPUB: tüm bölümler, içindekiler ve kitabın başlığı; kitabın dili hedef dil olur. Görüntülere, stillere ve yazı tiplerine dokunulmaz.
* Word, PowerPoint, OpenDocument ve RTF: her paragrafın tamamı (kalın kısımlar veya bağlantılar olsa bile), üst bilgiler, alt bilgiler, notlar ve açıklamalar. Paragraf stilleri korunur; bir paragraf biçimleri karıştırıyorsa çeviri paragrafın başındaki biçimi alır.
* Excel ve OpenDocument tabloları: metin hücreleri; sayılara ve formüllere dokunulmaz.
* HTML: görünür metin, başlık ve görüntülerin alternatif metinleri; betiklere, stillere ve kod bloklarına dokunulmaz.
* Altyazılar: her altyazının metninin tamamı, aynı sayıda satıra dağıtılır; zamanlamalara ve stillere dokunulmaz.
* Yerelleştirme: insanlar için olan metinler (PO’nun msgstr’si, XLIFF’in target’ı, JSON veya YAML değerleri...), asla anahtarlar veya tanımlayıcılar değil.
* PDF: her sayfanın metni, paragraflar halinde birleştirilir. Bir PDF düzeni korunarak yeniden yazılamaz, bu yüzden çeviri her sayfa için bir bölümle yeni bir belge olarak kaydedilir: varsayılan olarak HTML ya da «Çeviriyi şuraya kaydet» alanındaki uzantıyı değiştirirseniz Word, OpenDocument, RTF, EPUB, Markdown veya metin. Taranmış PDF’ler (metinsiz, sayfaları JPEG görüntüsü olan) Windows metin tanıma ile okunur; parolayla korunan PDF’ler okunamaz.
* Görüntüler: metinleri Windows OCR ile tanınır ve çeviri, PDF’lerde olduğu gibi yeni bir belge olarak kaydedilir.

Eski Word belgeleri (.doc) desteklenmez: önce kelime işlemcinizle DOCX, ODT, RTF veya metne dönüştürün.

### Program çeviri dosyaları (.po ve diğerleri)

Yerelleştirme dosyaları çevrilirken programlamadan gelen ve çevrilmemesi gereken her şey korunur:

* Biçim yer tutucuları: `%s`, `%d`, `%1$s`, `%(ad)s` (adda boşluk olsa bile, örneğin `%(number of participants)s`), `{0}`, `{ad}`, `{0:.2f}`, `${degisken}`, `<b>` gibi etiketler, `&amp;` gibi varlıklar, web adresleri ve yollar. Çekirdek bunları çevirmeden önce ayırır ve sonra yerlerine koyar; model birini kaybederse hiçbiri kaybolmasın diye metin parça parça çevrilir.
* Erişim tuşları: Windows, wx ve Qt’nin «&» işareti (bir sözcüğün ortasında olsa bile, örneğin «İçeri&k») ve GTK’nin bir sözcüğün başındaki «_» işareti. Çevirmeden önce kaldırılır ve çeviriye, varsa aynı harfe (bir iletişim kutusunda harfler tekrarlanmasın diye), yoksa ilk harfe yeniden konur.
* Sekmeden sonraki klavye kısayollarına («&Aç...\tCtrl+O»), baştaki ve sondaki satır sonlarına, «msgctxt»e, açıklamalara, işaretlere («#, c-format») ve eski girdilere («#~») dokunulmaz.
* Çoğul biçimler hedef dile uyarlanır: «Plural-Forms» üst bilgisi ve «msgstr[n]» sayısı (Rusça veya Lehçede üç, Japonca veya Çincede bir...). Üst bilgi yeni dili ve «charset=UTF-8»i belirtir.

Gerçek dosyalarla denendi (NVDA, GNOME Calculator, Gajim ve XeTranslate’in kendisi, 7000’den fazla ileti): hepsi gettext’in `msgfmt --check` denetiminden hatasız ve hiçbir yer tutucu veya erişim tuşu kaybetmeden geçer. Çevirinin kalitesi modele bağlıdır: yayımlamadan önce gözden geçirin ve her zaman aynı şekilde çevrilmesi gereken terimler için sözlükçeyi kullanın.

## Uzun metin çevirme

Herhangi bir uzunluktaki metni çevirip belge olarak kaydetmek için:

1. Araçlar, XeTranslate, “Uzun metin çevir...” yolunu açın veya katmandaki X harfini kullanın.
2. Metni **Özgün metin** alanına yazın veya yapıştırın ya da yukarıdaki tüm biçimleri kabul eden **Dosya aç** (Alt+O) ile bir dosyadan yükleyin.
3. **Kaynak dili** ve **Hedef dili** seçip **Çevir** (Alt+Ç) düğmesine basın. İlerleme çubuğu ve durum ne kadar ilerlediğini bildirir; işlem sürerse sesli uyarı çalar. **Çeviriyi iptal et** (Alt+İ) işlemi durdurur.
4. Çeviri **Çevrilen metin** alanında görünür; burada gözden geçirip düzeltebilirsiniz.
5. **Çeviriyi kaydet** (Alt+Y) yeni bir belge oluşturur. Kaydetme iletişim kutusundaki dosya türünden biçimi seçin: metin, Word, OpenDocument, RTF, HTML, EPUB veya Markdown.

Ayrıca **Çeviriyi kopyala** (Alt+P) ve **Dilleri değiştir** (Alt+E) düğmeleri vardır; ikincisi iki metni de birbiriyle değiştirir.

Her satır ayrı çevrilir ve boş satırlar korunur. Biçimlendirilmiş olarak kaydederken “#”, “##” veya “###” ile başlayan satırlar o düzeyde başlığa, “- ” veya “* ” ile başlayanlar ise liste öğesine dönüştürülür.

## Aynı anda tek uzun çeviri

İstediğiniz çeviriler (dosya, klasör, uzun metin, seçim, pano, çevrilecek metin yaz, yeniden çevirme, alternatifler, OCR ve sayfanın tamamı) birer birer yapılır. Biri sürerken başka birini isterseniz NVDA «Bekleyin: zaten süren bir çeviri var» der ve hangisi olduğunu söyler; bittiğinde bir sonrakini isteyebilirsiniz.

Böylece çevirmenin bir kısmı anlık konuşma çevirisi için her zaman boş kalır; bu çeviri bir dosya çevrilirken her pencerede normal şekilde çalışmaya devam eder. 468.000 karakterlik bir belgeyle ölçüldü: çevirisi boyunca anlık konuşma cümle başına ortalama 51, en fazla 86 milisaniye sürdü. «Motor ve bellek» sekmesinde «Eş zamanlı çeviriler» değerini 1’e düşürürseniz bir dosya çevrilirken konuşma gecikebilir; 2 önerilir.

## Güncellemeler

XeTranslate iki şekilde güncel kalır; ikisi de Seçenekler, «İndirmeler ve güncellemeler» sekmesinden ayarlanabilir.

### Eklentinin yeni sürümleri

* **Eklenti güncellemelerini otomatik olarak kontrol et** açıkken (varsayılan olarak açıktır) XeTranslate, NVDA başladıktan birkaç saniye sonra ve ardından günde bir kez GitHub’da yeni sürüm olup olmadığını kontrol eder. Bağlantı yoksa veya yenilik yoksa hiçbir şey söylemez.
* İstediğiniz zaman Araçlar, XeTranslate, **Güncellemeleri kontrol et...** yoluyla da kontrol edebilirsiniz; bu yol sonucu her zaman bildirir.
* Yeni bir sürüm varsa, yeni ve kurulu **sürümü**, indirme boyutunu ve o sürümün **yeniliklerini** kendi dilinizde gösteren, ok tuşlarıyla okuyabileceğiniz bir pencere açılır. Düğmeleri:
  * **İndir ve kur** (Alt+K): sürümü indirir, özgün ve eksiksiz olduğunu kontrol eder, kurar ve NVDA’yı yeniden başlatmayı önerir. Modeller ve yapılandırma korunur.
  * **Daha sonra hatırlat** (Alt+H veya Escape): şimdi kurmaz; bir sonraki kontrolde yeniden bildirilir.
  * **Bu sürümü atla** (Alt+A): o sürümü bir daha bildirmez (daha sonra Güncellemeleri kontrol et ile kurabilirsiniz).
* Güvenlik: yayımlanan her sürüm, yazar tarafından dijital olarak imzalanmış bir bildirim dosyası içerir (3072 bit RSA). XeTranslate bir paketi yalnızca imza geçerliyse, boyutu ve SHA-256 değeri imzalananlarla eşleşiyorsa ve gerçekten duyurulan sürümdeki XeTranslate ise kurar. Değiştirilmiş veya başkasıyla yer değiştirilmiş bir paket kurulmaz. Her şey HTTPS üzerinden yapılır.

### Çeviriler ve rehberler

**Dilleri ve belgeleri otomatik olarak güncelle** açıkken (varsayılan olarak açık), XeTranslate arayüz çevirilerini ve yeni veya düzeltilmiş kılavuzları depoda yayımlanır yayımlanmaz, eklentinin yeni bir sürümünü beklemeden, günde en fazla bir kez indirir. Örneğin biri XeTranslate’i başka bir dile çevirirse, hiçbir şeyi yeniden kurmadan alırsınız. Güncellendiklerinde NVDA bunu bildirir ve değişiklikler NVDA yeniden başlatıldığında görünür.

Yazarın Actualizador-Recursos-NVDA sistemini kullanır: <https://github.com/hxebolax/Actualizador-Recursos-NVDA>. XeTranslate’i başka bir dile çevirmek için «Arayüz dili» bölümüne bakın.

**Modelleri ve sözlükleri indirmek için İnternet bağlantısına izin ver** seçeneğini kapatırsanız XeTranslate güncellemeleri de denetlemez.

## İki dilli kip, alternatifler ve kuşkulu çeviriler

* **İki dilli kip** (katmanın B harfi veya «Anlık çeviri» sekmesindeki onay kutusu): NVDA önce özgün metni, sonra çevirisini söyler. Kaynak dil sabitse her bölüm kendi dilinin sesiyle söylenir.
* **Alternatifler** (N harfi): son çevrilen metnin olası çevirilerini en olasıdan en az olasıya, güven düzeyleriyle (en iyisi, yüksek, orta, düşük) gösteren bir pencere açar. **Enter** veya **Seçileni kopyala** onu panoya kopyalar.
* **Daha yüksek kaliteyle yeniden çevir** (Q harfi): son metni daha çok olasılığı inceleyerek (daha yavaş) yeniden çevirir ve sonucu söyler.
* **Kuşkulu çeviri uyarısı** («Sesler» sekmesi, varsayılan olarak kapalı): model çevirisinden pek emin olmadığında, örneğin anlamsız metinde veya yanlış algılanan bir dilde, kısa bir uyarı sesi çalar. Eşik, doğru cümleler ve anlamsız cümleler ölçülerek her model ailesi için ayarlanmıştır; böylece normal çevirilerde çalmaz.

## Metin tanıma (OCR) ve oyun kipi

NVDA’nın metin olarak okuyamadığını (görüntüler, oyunlar, erişilemeyen programlar, metin içeren videolar) çevirmek için:

* **G**: nesne sunucusundaki nesneyi tanır ve çevirir. **V**: geçerli pencereyi. **Z**: tüm ekranı. Bir yakalama sesi çalar, ardından NVDA çeviriyi söyler (veya «Seçimin ve tanınan metnin çevirisini bir iletişim kutusunda göster» açıksa bir iletişim kutusunda gösterir). Ekran perdesi açıkken de çalışır.
* **J**: **oyun kipi**. Pencereyi kısa aralıklarla (varsayılan olarak 1,5 saniye, ayarlanabilir) okur ve yalnızca beliren yeni metni, örneğin bir oyunun diyaloglarını, çevirir. Kapatmak için J’ye yeniden basın.

Windows metin tanıma çevrimdışı olarak kullanılır. «Araçlar» sekmesindeki **Metin tanıma (OCR) dili** dili seçmenizi sağlar; varsayılan olarak, Windows’ta yüklüyse kaynak dil, değilse NVDA’da yapılandırılan dil kullanılır.

## Çevrimdışı sözlükler

Tek bir sözcüğe anlamlarıyla birlikte çevrimdışı bakmak için:

1. Araçlar, XeTranslate, «Çevrimdışı sözlükler...» seçeneğini açın (veya katmanın 3 harfi).
2. İlk seferde **Kataloğu güncelle**’ye (Alt+A) basın: freedict.org’dan sözlük listesini (yaklaşık 350) indirir.
3. **Göster** (Alt+G) alanında «Dillerim», «Yüklü olanlar» veya «Tümü» seçeneğini seçin ve **Dil ara** (Alt+R) alanında ada veya koda göre filtreleyin.
4. Bir sözlük seçin ve **İndir**’e (Alt+N) veya Enter’a basın. Kurulmadan önce SHA-512 toplamı denetlenir. **Kaldır** (Alt+K) onu siler.

Ardından bir sözcük seçin veya inceleme imlecini üzerine getirin ve katmanın **1** harfine basın: çevirileri ve anlamlarıyla bir pencere açılır. Seçeneklerdeki kaynak dilden hedef dile sözlük kullanılır (otomatik kaynakla sözcüğün dili algılanır). FreeDict sözlüklerinin kendi özgür lisansları vardır, genellikle GPL; her birinin lisansı kendi klasöründe tutulur.

## Sayfanın tamamını çevirme

Bir web tarayıcısında veya tarama kipindeki bir belgede, katmanın **2** harfi sayfanın tamamını çevirir ve başlıkları (düzeyleriyle) ve listeleri koruyarak bir NVDA penceresinde gösterir; böylece her zamanki hızlı gezinme tuşlarıyla (başlıklar için H, listeler için L...) okuyabilirsiniz. Sayfa çok büyükse kaydedin ve «Dosya çevir» seçeneğini kullanın.

## Geçmiş

Katmanın **Y** harfi (veya Araçlar, XeTranslate, «Çeviri geçmişi...») anlık ve istenen son çevirileri en yeniden en eskiye, özgün metin, uygulama, saat ve kuşkulu olup olmadığıyla gösterir. **Geçmişte ara** (Alt+G) siz yazarken filtreler; **Enter** veya **Çeviriyi kopyala** (Alt+K) çeviriyi kopyalar; ayrıca **Özgün metni kopyala**, **Tümünü kopyala** ve **Geçmişi temizle** de vardır. Geçmiş yalnızca bellekte tutulur (kaç girdi tutulacağı «Araçlar» sekmesinde; 0 onu kapatır). **K** harfi son çeviriyi doğrudan kopyalar.

## Control+H ile yardım

Eklentinin herhangi bir penceresinde (seçenekler ve sekmeleri, model yöneticisi, profiller, sözlükçe, liste yapılandırması, dosya çevirme, uzun metin, çevrilecek metin yaz, çeviri sonucu, geçmiş, alternatifler, sözlükler ve yeni sürüm penceresi) **Control+H** odaklanmış denetimin adını, ne işe yaradığını, değiştirirseniz neyin değiştiğini ve hangi değerin önerildiğini söyler.

## Eklentinin listeleri

Tüm listeler (modeller, indirmeler, sözlükçe, geçmiş, alternatifler, sözlükler) aynı şekilde çalışır:

* **Yukarı ve aşağı oklar**: satır değiştirir.
* **Sol ve sağ oklar**: geçerli satırın önceki veya sonraki sütununu okur.
* **Control+1 ile Control+9**: o sütunu doğrudan okur.
* **Boşluk**: onay kutusunu işaretler veya işaretini kaldırır (model listesinde). Boşluk asla bir şey açmaz.
* **Control+A** hepsini işaretler, **Control+Shift+A** işaretleri kaldırır.
* **Enter**: ana işlem (Modellerde bilgi; İndirmelerde hatanın açıklaması; geçmişte ve alternatiflerde kopyalama; Sözlüklerde indirme veya kaldırma).
* İndirmelerde **Uygulama tuşu** veya Shift+F10: olası işlemleri içeren menü.

Sütunlarda gezinirken neyin söyleneceği ve yöneticide hangi sütunların hangi sırayla görüneceği Seçenekler, «Listeleri ve sütunları yapılandır» bölümünden seçilir.

## Model yöneticisi

Kalıcı (modal) olmayan bir penceredir: kapatabilirsiniz, indirmeler sürer.

### Filtreler

* **Kaynak** (Alt+K) ve **Hedef** (Alt+H): modelin dilleri. Açılışta hedef, yapılandırılan dildir.
* **Sağlayıcı** (Alt+S): Tümü, Firefox, OPUS-MT, Argos, HPLT, NLLB, M2M100 veya dil algılayıcısı. Çok dilliler (NLLB, M2M100 ve OPUS-MT grup modelleri) kaynak ve hedef filtrelerinde tüm dilleriyle görünür.
* **Göster** (Alt+G): «Önerilenler ve yüklüler» (her çift ve sağlayıcı için en iyi seçenek; OPUS-MT grup modelleri önerilmez), yalnızca yüklüler, yalnızca kullanılabilirler veya tüm uyumlular (büyük, daha yavaş varyantlar ve grup modelleri dahil).
* **Ara** (Alt+A): siz yazarken dil adına veya tanımlayıcıya göre filtreler.

### Model listesi

* **Modeller** (Alt+L), yapılandırılabilir sütunlarla: dil çifti, sağlayıcı, sürüm, indirme boyutu, durum ve ChrF kalitesi (yalnızca OPUS-MT yayımlar).
* Durumlar: “Kurulu”, “Kullanılabilir”, “Sırada”, “İndiriliyor %45”, “Doğrulanıyor”, “Ayıklanıyor”, “Dönüştürülüyor”, “Sınanıyor”, “Etkinleştiriliyor” ve nedeniyle birlikte “Uyumlu değil”.
* **Özet alanı** (Alt+Z): kaç model olduğu ve kaçını işaretlediğiniz; filtrelenen dil çiftinin zincirleme iki model gerektirip gerektirmediği; kataloğun tarihi.

### Düğmeler

* **İşaretlileri indir** (Alt+D): işaretli olanları ya da işaret yoksa odaktakini indirir ve kurar. Önce toplam boyutu belirtir.
* **İşaretlileri kaldır** (Alt+İ): işaretli yüklü modelleri onayla diskten siler.
* **İndirmeleri iptal et** (Alt+P): süren tüm indirmeleri durdurur (daha sonra sürdürülebilir).
* **Kataloğu güncelle** (Alt+Ğ): Firefox, OPUS-MT, Argos ve HPLT’nin sunduklarını sorgular (NLLB ve M2M100, dosyaları SHA-256 toplamıyla sabitlenmiş olarak eklentide yer alır).
* **Bilgi** (Alt+B veya Enter): modelin ayrıntıları, lisansı ve atfı.
* **Tercih edilen olarak kullan** (Alt+C): birden çok model olduğunda çifti için modeli sabitler.
* **Doğrula** (Alt+O): dosyaları SHA-256 toplamlarıyla denetler.
* **Dışa aktar** (Alt+R) ve **İçe aktar** (Alt+Ç): İnternet’i olmayan bilgisayarlara kurmak için «.xtmodel» paketleri.
* **Kapat** (Alt+T veya Escape).

### İndirmeler ve görevler

**İndirmeler ve görevler** listesi (Alt+V) tüm indirmeleri ve kurulumları gösterir: süren, kuyrukta, duraklatılmış, hatalı ve tamamlanmış olanlar; ilerlemeleri, hızları ve kalan süreleriyle. Yalnızca odaktaki indirme için geçerli işlemler etkinleşir:

* **Duraklat** (Alt+U): indirileni koruyarak indirmeyi durdurur.
* **Sürdür** (Alt+Ü): duraklatılmış, iptal edilmiş veya hatalı bir indirmeyi kaldığı yerden sürdürür; sunucu izin vermezse baştan başlar. Firefox modellerinde tamamlanmış ve doğrulanmış dosyalar yeniden indirilmez.
* **Hata ayrıntısı** (Alt+Y veya Enter): neyin başarısız olduğunu (bağlantı yok, İnternet kapalı, yer yetersiz, dosya bozuk, kaynak kaldırılmış...) ve ne yapılacağını açıklar.
* **Geçmişi temizle** (Alt+M): tamamlananları, hatalı veya iptal edilenleri, duraklatılmış olanları veya tüm bitmiş olanları kaldırır. Yüklü modelleri silmez.

Altında boş disk alanı ve modellerin kapladığı yer belirtilir. NVDA, yönetici kapalı olsa bile her indirmenin bittiğini bildirir («İndirmeler ve güncellemeler» sekmesinden değiştirilebilir).

## Seçenekler

NVDA menüsü, Tercihler, Seçenekler, «XeTranslate (çevirici)» kategorisi. Seçenekler sekmelere ayrılmıştır: sekme listesinde sol ve sağ oklar sekmeyi değiştirir; panelin herhangi bir denetiminden **Control+Page Down** ve **Control+Page Up** de değiştirir (Control+Tab, NVDA’nın her yerinde olduğu gibi kategoriyi değiştirmeye devam eder). Her seçeneğin Control+H ile yardımı vardır.

### Genel sekmesi

* **Kaynak dil**: «Otomatik (algıla)» veya sabit bir dil. Sabit bir dille, zaten açıkça hedef dilde olan korunur.
* **Hedef dil**: varsayılan olarak NVDA arayüzünün dili.
* **Dil algılanmazsa varsay**: çok kısa veya belirsiz metinler için. Varsayılan olarak özgün metin korunur.
* **NVDA başlarken çeviriyi etkinleştir.**
* **Modelleri ve sözlükleri indirmek için İnternet bağlantısına izin ver**: kapatılırsa XeTranslate ağı hiç kullanmaz.
* **Model yöneticisi** ve **Çevrimdışı sözlükler** düğmeleri.

### Anlık çeviri sekmesi

* **Karışık dilleri cümle cümle algıla.**
* **Zaten hedef dilde olanı koru.**
* **NVDA’nın kendi dilinde zaten söylediği rolleri ve durumları çevirme** («düğme», «işaretli»...).
* **Sesi hedef dile değiştir.**
* **Sürekli okumayı çevir.**
* **Çeviriyi braille ekranında göster** (kapalıyken braille özgün metinde kalır).
* **İki dilli kip**: önce özgün metni, sonra çeviriyi söyle.
* **Yalnızca iletileri ve bildirimleri çevir**: NVDA’nın ve uygulamaların uyarılarını ve Windows bildirimlerini çevirir; menüler, düğmeler ve belgelerde gezinmeyi kendi dilinde bırakır.
* **Dil filtresi** ve **Filtre dilleri**: tüm dilleri çevir, işaretli dilleri asla çevirme (örneğin anladığınız bir dil) veya yalnızca işaretlileri çevir. Anlık konuşmaya ve sayfanın tamamına uygulanır.

### Algılama ve süreler sekmesi

* **Algılama güven eşiği** (45 önerilir).
* **Bir metni çevirmek için en az harf sayısı** (2 önerilir).
* **Bir çeviri için en uzun bekleme süresi**: aşılırsa özgün metin okunur (2500 ms önerilir).
* **Eş zamanlı bekleme**: 0 (önerilen), NVDA’nın bir çeviriyi beklerken asla durmaması demektir.

### Sesler sekmesi

* **Açıp kapatırken ve komut katmanında sesler**: ayrıca indirmeler ve uzun çeviriler bittiğinde, hatalarda ve OCR için ekran yakalanırken.
* **Uzun bir metin çevrilirken ses çal**: sürerse, bitene kadar yumuşak bir ses çalar. Anlık konuşma çevirisi bunu asla kullanmaz.
* **Bir çeviri kuşkulu göründüğünde sesli uyarı** (varsayılan olarak kapalı).

### Araçlar sekmesi

* **Seçimin ve tanınan metnin** ve **panonun çevirisini bir iletişim kutusunda göster** (varsayılan olarak kapalı).
* **Çeviriyi panoya da kopyala** (varsayılan olarak kapalı).
* **Yazılan metin yapıştırıldıktan sonra panoyu geri yükle** (açık, önerilen).
* **Çeviri alternatiflerinin sayısı** (4).
* **Geçmişte tutulan çeviriler** (100; 0 kapatır).
* **Metin tanıma (OCR) dili** ve **Oyun kipi aralığı** (1500 milisaniye).

### Motor ve bellek sekmesi

* **Işın arama genişliği** (1 önerilir: en hızlısı ve anında iptale izin verir).
* **Model başına iş parçacığı** (1) ve **Eş zamanlı çeviriler** (2).
* **Aynı anda yüklü model sayısı** (2): daha çok model beklemeden dil değiştirir ama daha çok bellek kullanır.
* **Çeviri önbelleği girdileri** (4000; 0 kapatır).
* **Her uygulamanın çevirilerini oturumlar arasında sakla** (açık): zaten çevrilmiş menüler ve düğmeler, NVDA yeniden başlatıldıktan sonra da anında çevrilmiş olarak söylenir. Model, aile veya sözlükçe değiştiğinde kendiliğinden temizlenir.
* **Kullanılmayan modelleri bellekten şu süre sonra boşalt** (15 dakika; 0 = asla): kullanılmayan modellerin belleğini boşaltır; gerektiğinde kendiliğinden yeniden yüklenirler.
* **Pivot dilli yollara izin ver**: doğrudan bir model yoksa iki modeli zincirle.
* **Birden çok varsa tercih edilen aile**: Firefox (önerilen), OPUS-MT, Argos veya HPLT. Çok dilliler yalnızca başka model yoksa kullanılır.

### İndirmeler ve güncellemeler sekmesi

* **Eş zamanlı indirmeler** (2).
* **İndirme bildirimleri**: hiçbiri, bittiğinde veya başarısız olduğunda ya da her %25’te de.
* **Eklenti güncellemelerini otomatik olarak denetle** ve **Dilleri ve belgeleri otomatik olarak güncelle**: «Güncellemeler» bölümüne bakın.

### Profiller ve yedek sekmesi

* **Uygulamaya göre profiller**, **Sabit terimler (sözlükçe)**, **Listeleri ve sütunları yapılandır**, **Yapılandırmayı dışa aktar** ve **Yapılandırmayı içe aktar** düğmeleri. Dışa aktarma tüm seçenekleri, profilleri, tercih edilen modelleri ve sözlükçeyi (modelleri değil) bir JSON dosyasına kaydeder; bir yedek tutmak veya başka bir bilgisayara taşımak için. İçe aktarırken var olmayan veya geçerli olmayan seçenekler yok sayılır.
* **Kaldırırken XeTranslate’in tüm izlerini sil** (varsayılan olarak kapalı): eklentiyi Eklenti Mağazası’ndan kaldırırken işaretliyse, NVDA yeniden başladığında XeTranslate’ten hiçbir şey kalmaz: NVDA yapılandırmasındaki bölümü (nvda.ini ve yapılandırma profilleri), Girdi hareketlerinde ona atadığınız tuşlar ve kullanıcı yapılandırmasındaki modelleri, sözlükleri, çeviri belleğini ve sözlükçeyi içeren «xeTranslate» klasörü. Eklenti güncellenirken hiçbir şey silinmez. İşaretsizse her şey korunur ve yeniden kurulum her şeyi olduğu gibi bulur.

### Uygulamaya göre profiller

Her uygulama için (NVDA modül adıyla, örneğin “firefox” veya “winword”): kendi kaynak ve hedef diliyle, genel yapılandırmaya göre, her zaman veya hiçbir zaman çevirme. **Uygulama ekle** son kullanılan uygulamayı önerir. “Geçerli uygulamanın çeviri kipini değiştirir” komutuyla (katmanda P harfi) anında da değiştirilebilir.

### Sabit terimler (sözlükçe)

Önceliği olan çeviriler:

* **Çevirmeden önce metnin tamamını değiştir**: parçanın tamamı eşleşirse (örneğin «Home» düğmesi «Ana sayfa» olarak söylenir).
* **Çevirideki sözcükleri düzelt**: herhangi bir çevirinin içindeki bir sözcüğü değiştirir.
* **Terimi cümlelerin içinde koru**: çevirirken bir sözcüğü veya adı (örneğin bir programın veya markanın adı) korur ve cümlenin geri kalanını bozmadan sizin belirttiğiniz biçimde yazar.

Her girdi kaynak dili (veya «Herhangi biri»), hedef dili ve büyük-küçük harf ayrımı yapıp yapmadığını belirtir. **İçe aktar**, JSON veya sekmeyle ayrılmış metni (kaynak, hedef, özgün metin, çeviri) kabul eder.

### Listeleri ve sütunları yapılandırma

* Bir hücre okunurken ne söyleneceği: satır numarası, sütun adı ve içerik (üçü de kapatılırsa içerik söylenir).
* Model yöneticisinin sütunları: göstermek için işaretleyin, **Yukarı** ve **Aşağı** ile sıralayın. **Sıfırla** fabrika ayarlarına döner.

## Anlık çeviri nasıl çalışır

NVDA konuşacağı zaman XeTranslate metni sentezleyiciden önce alır. Çeviri zaten bellekteyse anında söylenir. Değilse, DLL arka planda çevirirken özgün konuşma birkaç milisaniye ertelenir; ardından çeviri aynı sırayla, tüm duraklamalar, ton değişiklikleri ve sürekli okuma dizinleriyle söylenir. Control’e basmak, odağı değiştirmek veya konuşmanın başka herhangi bir şekilde iptal edilmesi bekleyeni atar: iptal edilmiş bir ileti asla yeniden ortaya çıkmaz. Bir şey başarısız olursa veya çok uzun sürerse özgün metin bir kez okunur.

Parola alanları, harf harf heceleme, NVDA’nın kendi arayüzü ve eklentileri, güvenli masaüstündeki hiçbir şey ve Windows kilitliyken (kilit ekranı) hiçbir şey asla çevrilmez.

NVDA konuşması kapalıyken veya bip kipindeyken hiçbir şey çevrilmez, çünkü NVDA söylemeyecektir. İsteğe bağlı konuşma kipinde NVDA yalnızca bunu isteyen komutlarla konuşur (örneğin başlığı bildirme); o zaman XeTranslate çeviriyi en fazla bir buçuk saniye bekler ve zamanında gelmezse özgün metin söylenir. XeTranslate’in yalnızca bir şey söylemeye yarayan komutları (durum, özgün metni veya çeviriyi tekrarlama, dili algılama ve son çeviriyi kopyalama) bu kipte de konuşur.

## Veriler nerede saklanır

Modeller, katalog, sözlükçe, sözlükler ve uygulamaya göre çeviri belleği («cache» alt klasörü), NVDA yapılandırma klasöründe, «xeTranslate» alt klasöründe saklanır (taşınabilir bir kopyada, kendi yapılandırma klasörünün içinde). Eklenti güncellendiğinde kaybolmazlar. Kaldırıldığında bu klasör korunur; ancak «Profiller ve yedek» sekmesinde «Kaldırırken XeTranslate’in tüm izlerini sil» seçeneğini işaretlediyseniz klasör, yapılandırma ve eklentinin hareketleri de silinir.

## Arayüz dili

Eklenti NVDA’nın dilini kullanır: İspanyolca, İngilizce veya Türkçe (Umut KORKMAZ’ın çevirisi). Başka bir dile çevirmek için depodaki `xeTranslate.pot` şablonunu Poedit ile kullanın (projedeki docs/Traducciones.md dosyasına bakın).

## Gizlilik

* Çeviri ve algılama tamamen yereldir.
* Yalnızca «Kataloğu güncelle», indirmeler ve güncellemeler sağlayıcıların resmi sunucularına (Mozilla, Helsinki Üniversitesi, Argos, HPLT, NLLB ve M2M100 için Hugging Face, FreeDict, GitHub ve fastText için Facebook) her zaman HTTPS üzerinden ve asla metninizle birlikte olmadan bağlanır. Dosyalar SHA-256 toplamlarıyla denetlenir (FreeDict’te SHA-512).
* Metin tanıma, yine çevrimdışı olan Windows OCR’yi kullanır.
* Geçmiş yalnızca bellekte yaşar. Uygulamaya göre çeviri belleği bilgisayarınıza kaydedilir («Motor ve bellek» sekmesinden kapatılabilir); asla bilgisayardan çıkmaz.

## Lisanslar

XeTranslate özgür yazılımdır: Telif hakkı (C) 2026 Héctor J. Benítez Corredera, GNU GPL sürüm 2 veya sonrası altında (NVDA ile aynı lisans ailesi). Üçüncü taraf bileşenler ve lisansları AVISOS_TERCEROS.txt dosyasında ve «XeTranslate hakkında» bölümündedir.

Modeller dahil değildir; yazarlarından indirilir:

* Firefox Translations (Mozilla): MPL 2.0.
* OPUS-MT (Helsinki-NLP, Tatoeba Challenge): CC-BY 4.0. Kaynak: Tiedemann ve Thottingal, «OPUS-MT — Building open translation services for the World», EAMT 2020.
* Argos Translate: her paketin README dosyasındaki lisans ve atıf (Bilgi düğmesi).
* HPLT: CC-BY 4.0 (Avrupa Birliği tarafından finanse edilen HPLT projesi).
* NLLB-200 (Meta): CC-BY-NC 4.0, yalnızca ticari olmayan kullanım için.
* M2M-100 (Meta): MIT.
* FreeDict sözlükleri: her birinin kendi özgür lisansı (genellikle GPL), kendi klasöründe saklanır.
* fastText lid.176: CC BY-SA 3.0 (Facebook AI Research).

Yeni sesler OpenGameArt’tan, CC0 lisansıyla (kamu malı); ayrıntılar «sonidos» klasöründeki CREDITOS.txt dosyasındadır.

## Sorun giderme

* **Bir tuşa basınca hiçbir şey olmuyor**: eklentide tuş yoktur; Girdi hareketlerinde atayın («Tuş atama» bölümü) veya menüyü kullanın.
* **Hiçbir şey çevrilmiyor**: durum komutuyla (katmanın E harfi) çevirinin etkin olduğunu ve dilleriniz için bir model olduğunu denetleyin. Otomatik kaynak ve çok kısa metinlerde algılayıcıyı kurun veya «Dil algılanmazsa varsay» alanında bir dil seçin. Windows kilitliyken veya NVDA konuşması kapalıyken hiçbir şey çevrilmez.
* **Çevirirken «Bekleyin: zaten süren bir çeviri var» diyor**: önceki çeviriyi bitirin veya iptal edin (Dosya çevir’de veya Uzun metin çevir’de) ve yeniden deneyin. Durum komutu (E harfi) hangisinin sürdüğünü söyler.
* **Bir dosya çevrilemiyor**: biçiminin desteklenen biçimler listesinde olduğunu ve dosyanın bozuk olmadığını veya başka bir program tarafından kilitlenmediğini denetleyin. .doc için önce dönüştürün. Parolayla korunan bir PDF okunamaz.
* **OCR kullanılamıyor diyor**: Windows’ta metin tanıma özellikli bir dil kurun (Ayarlar, Saat ve dil, Dil, dil seçenekleri).
* **1 harfi sözlük olmadığını söylüyor**: «Çevrimdışı sözlükler» bölümünden dilleriniz için olanı kurun. Otomatik kaynakla sözcük başka bir dilde algılanabilir: sabit bir kaynak dil seçin veya daha fazla metin seçin.
* **Çevrilecek metin yaz hiçbir şey yapıştırmıyor**: iletişim kutusunu açmadan önce odağın bir metin alanında olduğunu denetleyin. Değilse çeviri panoda kalır ve Control+V ile yapıştırabilirsiniz.
* **Bir model «Uyumsuz» olarak görünüyor**: OPUS-MT «tiny» modelleri CTranslate2’nin desteklemediği bir çözücü kullanır (yaklaşık 55 model). Çift için başka bir model (genellikle Firefox, OPUS-MT veya HPLT) ya da çok dilli bir model seçin.
* **Bir indirme başarısız oluyor**: üzerine gidin, Hata ayrıntısı’na basın ve talimatı izleyin; çoğu zaman Sürdür yeterlidir.
* **NVDA yavaş veya çok bellek kullanıyor**: Firefox modellerini kullanın, «Aynı anda yüklü model sayısı»nı azaltın, «big» varyantlardan kaçının ve NLLB-200 ile M2M-100’ü başka modeli olmayan çiftlere bırakın (her biri yaklaşık 500 ile 650 MB bellek kaplar). «Kullanılmayan modelleri bellekten boşalt» seçeneği kullanılmadıklarında belleği boşaltır.
* **Bir süre çeviri yapılmadıktan sonra ilk cümle gecikiyor**: model kullanılmadığı için bellekten boşaltılmıştı; kendiliğinden yeniden yüklenir. Her zaman yüklü tutmak için «Motor ve bellek» sekmesinde 0 yapabilirsiniz.
* **NVDA yanıt vermezse**: eklentiler olmadan yeniden başlatın (Çıkış menüsü, «Eklentiler devre dışı olarak yeniden başlat» veya NVDA başlarken Shift’i basılı tutun) ve XeTranslate’i eklenti mağazasından devre dışı bırakın.
