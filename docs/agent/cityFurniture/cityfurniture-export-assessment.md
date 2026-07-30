# CityFurniture Import/Export Assessment

## Amaç

Bu not, CityFurniture tarafında mevcut importer/exporter davranışını ve konuşmada ortaya çıkan geliştirme alanlarını toparlar. Odak soru:

> Çöp kovası, bank, sokak lambası, otobüs durağı gibi dış mekan nesnelerini CityGML `frn:CityFurniture` olarak doğru import/export edebiliyor muyuz?

## Kısa Sonuç

Sistem CityFurniture için explicit geometri ve temel semantik attribute düzeyinde hazır görünüyor.

Mevcut kanıtlar:

- `CityFurniture` / `frn:CityFurniture` feature mapping mevcut.
- `frn:class`, `frn:function`, `frn:usage` import sırasında Blender custom property olarak korunuyor.
- Aynı attribute'lar export sırasında XML'e geri yazılıyor.
- CityGML 2.0 export'ta regular mesh geometri `frn:lodXGeometry` altında yazılıyor.
- CityGML 3.0 export'ta CityFurniture bina boundary surface yapısına flatten edilmiyor; simple LoD geometry / implicit geometry carrier olarak ele alınıyor.
- Mevcut contract test, CityFurniture fixture'larında geometri bulunduğunu ve building/construction `WallSurface` olarak yanlış yazılmadığını doğruluyor.

Ancak "production-ready" demeden önce CityFurniture implicit geometry ve terrain intersection davranışı fixture + test ile kanıtlanmalı.

## CityGML Modeli

CityGML'de çöp kovası, bank, lamba, otobüs durağı gibi dış mekan kent mobilyaları ayrı XML element tipleri olarak modellenmez. Temel yapı:

```xml
<frn:CityFurniture gml:id="...">
  <frn:class>...</frn:class>
  <frn:function>...</frn:function>
  <frn:usage>...</frn:usage>
  ...
</frn:CityFurniture>
```

Alt tür anlamı `class`, `function`, `usage` CodeType alanlarıyla taşınır. Örneğin:

- Çöp kovası: `frn:class = waste_basket` veya proje codelist'inde seçilen karşılık.
- Otobüs durağı: `frn:class = bus_stop` veya proje codelist'inde seçilen karşılık.

Bu değerler OGC şemasında serbest `gml:CodeType` olarak geçer. Şema XML açısından serbesttir, fakat iyi interoperability için proje veya kurum codelist'i gerekir.

## Bizdeki Mevcut Yapı

### Feature Mapping

Exporter helper tarafında `CityFurniture`, `frn:CityFurniture`, `furniture` gibi isimler `frn:CityFurniture` feature tipine eşleniyor.

İlgili dosyalar:

- `io/writer/helpers.py`
- `io_v2/writer/helpers.py`

### Attribute Import/Export

Importer, CityFurniture feature'larından şu alanları okuyor:

- `frn:class`
- `frn:function`
- `frn:usage`

Exporter aynı property'leri tekrar CityGML'e yazıyor.

İlgili dosyalar:

- `io/reader/importer.py`
- `io_v2/reader/importer.py`
- `shared/attribute_utils.py`
- `shared/feature_parser.py`

### Explicit Geometry Export

CityGML 2.0 için regular mesh geometri `frn:lodXGeometry` altında yazılıyor. Bu doğru yapı; CityFurniture yüzeyleri bina `WallSurface`/`RoofSurface` gibi semantic boundary surface'lere dönüştürülmemeli.

CityGML 3.0 için CityFurniture simple feature olarak ele alınıyor. Mevcut contract test, CityFurniture geometrisinin building/construction `WallSurface` olarak flatten edilmediğini kontrol ediyor.

İlgili test:

- `scripts/tests/test_cityfurniture_export_contract.py`

Çalıştırılan komut:

```bash
python3 scripts/tests/test_cityfurniture_export_contract.py
```

Sonuç:

```text
[TEST] OK - CityFurniture and Transportation export contracts are preserved
```

## Implicit Geometry Durumu

Diğer agent'in önerisindeki en önemli uyarı implicit geometry idi. Bu uyarı yön olarak doğru, fakat "destek yok" demek repo kanıtıyla tam uyuşmuyor.

Kodda CityFurniture implicit geometry için aktif handle'lar var:

- Importer `ImplicitGeometry` varlığını algılıyor.
- Importer CityFurniture mesh'ini `ImplicitGeometry` olarak işaretleyebiliyor.
- CityGML 3 exporter, CityFurniture için `lodXImplicitRepresentation` + `ImplicitGeometry` + `transformationMatrix` + `referencePoint` + `relativeGeometry` yazan aktif branch içeriyor.
- CityGML 2 exporter tarafında da `frn:lod2ImplicitRepresentation`, `core:ImplicitGeometry`, `core:relativeGMLGeometry` ve `transformationMatrix` yazan branch'ler mevcut.

Fakat burada henüz yeterli kanıt yok:

- CityFurniture özelinde implicit import -> export roundtrip testi görülmedi.
- CityGML 2 implicit branch karmaşık ve bazı eski yorumlanmış bloklar içeriyor; XSD sırası, namespace ve clone reference davranışı testle doğrulanmalı.
- CityGML 3 tarafında explicit mesh'i implicit carrier olarak yazan davranış bilinçli görünüyor, ama tüketici araçlarla uyumluluğu fixture bazında kanıtlanmalı.

Bu nedenle mevcut verdict:

> Implicit geometry desteği kodda var, fakat CityFurniture için production-ready kabul etmeden önce fixture + XSD validation ile kanıtlanmalı.

## Terrain Intersection Durumu

CityGML 2.0 CityFurniture şemasında `lodXTerrainIntersection` alanları var. Bunlar mobilyanın zeminle kesişim/oturma eğrisini temsil edebilir.

Mevcut konuşma kapsamında importer/exporter'da CityFurniture terrain intersection roundtrip kanıtı bulunmadı. Bu alan CityFurniture için kritik bir ilk MVP gereksinimi olmayabilir, ama "tam kapsama" hedefleniyorsa ayrıca ele alınmalı.

## Codelist Eksikliği

Bugün sistem `frn:class`, `frn:function`, `frn:usage` değerlerini taşıyor, fakat değerleri standartlaştırmıyor.

Bu teknik olarak XML export'u geçersiz yapmaz. Ancak veri paylaşımında şu sorun çıkar:

- Bir üretici `bus_stop` yazabilir.
- Başka biri `BUS_STOP` yazabilir.
- Başka biri `public_transport_stop` yazabilir.
- Hepsi XML olarak geçerli olabilir, ama tüketici taraf aynı anlamı otomatik çözemeyebilir.

Öneri:

- Proje codelist'i tanımlanmalı.
- UI veya dokümantasyon kullanıcıya önerilen değerleri göstermeli.
- İlk aşamada hard validation yerine warning yeterli olabilir.

Başlangıç codelist örnekleri:

```text
class:
- bus_stop
- waste_basket
- bench
- street_lamp
- traffic_sign
- traffic_signal
- advertising_column
- fountain

function:
- public_transport
- waste_collection
- seating
- lighting
- traffic_control
- information
- advertising
- recreation
```

Bu liste nihai standart değildir; proje, SIG3D/kurum/veri sağlayıcı codelist'ine göre karar vermeli.

## Önerilen Geliştirme İşleri

### 1. CityFurniture Implicit Fixture'ları

İki küçük fixture eklenmeli:

- CityGML 2.0 `frn:CityFurniture` + `frn:lod2ImplicitRepresentation`
- CityGML 3.0 `frn:CityFurniture` + `lod2ImplicitRepresentation`

Her fixture şunları içermeli:

- `gml:id`
- `frn:class`
- `frn:function`
- `transformationMatrix`
- `referencePoint`
- inline veya referenced relative geometry

### 2. Import -> Export Roundtrip Testi

Test şu kabul kriterlerini doğrulamalı:

- Feature `frn:CityFurniture` kalıyor.
- `frn:class`, `frn:function`, `frn:usage` korunuyor.
- Implicit geometry kaybolmuyor.
- `transformationMatrix` ve `referencePoint` anlamlı biçimde korunuyor.
- Çıktı building/construction `WallSurface` üretmiyor.

### 3. XSD Validation

CityGML 2.0 ve 3.0 implicit çıktılar XSD validation'dan geçirilmeli.

Özellikle kontrol edilmesi gerekenler:

- Element sırası
- Namespace prefix'leri
- `relativeGMLGeometry` vs `relativeGeometry`
- `xlink:href` ile clone/reference kullanımı

### 4. Codelist Stratejisi

Başlangıçta minimum iş:

- `docs/` altında CityFurniture codelist önerisi yaz.
- UI'da veya export öncesi validation'da bilinmeyen `frn:class/function/usage` değerleri için warning üret.

İleride:

- Configurable codelist dosyası.
- Import sırasında bilinmeyen kodları raporlama.
- Export sırasında "strict codelist validation" seçeneği.

### 5. Terrain Intersection Kararı

Karar verilmesi gereken soru:

> CityFurniture için `lodXTerrainIntersection` MVP kapsamına girecek mi, yoksa ileriki tam uyumluluk işi olarak mı kalacak?

MVP için ertelenebilir. Tam CityFurniture coverage hedefleniyorsa import/export roundtrip eklenmeli.

## Nihai Değerlendirme

Mevcut sistem için en doğru ifade:

> CityFurniture explicit geometry + temel semantic attributes için hazır. Implicit geometry desteği kodda var, fakat CityFurniture özelinde test kanıtı güçlendirilmeli. Codelist standardizasyonu ve terrain intersection desteği ise production/interoperability seviyesine çıkmak için ayrıca planlanmalı.

