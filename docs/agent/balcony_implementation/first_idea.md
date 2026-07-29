# Superseded

This file held an early balcony plan drafted without knowledge of this
repository's facade-authoring architecture. It was checked against the code and
against the project's own reference LoD3 fixtures, and replaced.

The accepted design is **[`design.md`](./design.md)**; the work is broken down
in [`issues/`](./issues/).

Where the original plan was wrong, for the record:

- `cj_*` custom properties — this project uses `cgml3_feature`,
  `cgml_parent_id`, `cgml_semantic_type`.
- A separate `BalconyProvider` ABC and modal operator — ADR 0004 D7 makes
  `place_semantic_element` the sole authoring API, and
  `FacadeElementDefinition.generator_name` already exists.
- A balcony-specific copy-paste / snap / AABB / GPU-overlay stage — that system
  already exists and is committed (`shared/alignment_geometry.py`,
  `shared/facade_alignment_overlay.py`, `shared/align_objects.py`).
- Export emitting `OuterFloorSurface` / `RailSurface` for a Loggia —
  `RailSurface` is not a CityGML 2.0 or 3.0 boundary surface type, and the
  exporter writes installation faces into a single `lod{N}Geometry >
  gml:MultiSurface` with no `boundedBy` at all.
- A boolean-modifier "physical recess" — ADR 0003 and
  `ops/cut_openings_display.py` already address wall openness more cheaply, and
  a real geometric recess is out of scope (`design.md` D9).
- Day estimates — this repository's tickets use Blocked-by / Status /
  checklist, without estimates.

The original text is kept below for provenance.

---

## Aşama 1: Parametrik Slab Balkon (1-2 gün)

### Kullanıcı hikayesi

Kullanıcı binanın LoD2/LoD3 modelini Blender'da açtı. Cephenin bir duvarına balkon eklemek istiyor. N-panel'de "Add Balcony" bölümünü açıyor, 4 parametrik tip görüyor (Slab, Slab+Railing, Cantilever, Loggia). "Slab" tipini seçiyor, altında parametre slider'ları açılıyor: Width=3.0m, Depth=1.2m, Thickness=0.15m, Height from floor=0.0m. "Place" butonuna basıyor. Mouse wall face'e gelince raycast yapılıyor, wall yüzeyi vurgulanıyor (yeşil overlay). Mouse hareket ettikçe slab preview geometrisi wall normali boyunca dışarı protrude edilmiş halde gösteriliyor. Sol tık ile commit ediliyor .

### Teknik mimari

Dört yeni dosya oluşturulur: `place_balcony_modal.py` (modal operator), `balcony_provider.py` (abstract base class), `balcony_templates.py` (parametrik geometri fonksiyonları), `wall_coords.py` (wall local 2D koordinat sistemi).

`BalconyProvider` abstract base class şunu tanımlar: her provider `create_geometry()` metodu ile bir `bmesh` üretir, `BalconyResult` döndürür (içinde bmesh, attachment face index'leri ve 2D footprint koordinatları). `SlabProvider` bunu 8 vertex, 6 face (box) ile implemente eder — wall'dan dışarı `wall_n` ekseni boyunca protrude eder .

`WallCoordinateSystem` wall face'in en büyük polygon'unun normalini alır, `world_up.cross(wall_n)` ile yatay `u` eksenini, `n.cross(u)` ile düşey `v` eksenini hesaplar. `world_to_local` ve `local_to_world` metodları ile tüm geometri hesapları basit 2D skaler işlemlere indirgenir .

Modal operator `invoke`'da draw handler ekler (`SpaceView3D.draw_handler_add`, `POST_VIEW`), `modal`'da her `MOUSEMOVE`'da raycast ile wall bulur, preview geometri üretir. Sol tık = commit (real mesh + custom property'ler + collection link), sağ tık/Esc = cancel (draw handler remove + bmesh free) .

Commit sonrası custom property'ler: `cj_type=BuildingInstallation`, `cj_balcony_template=slab`, `cj_balcony_params={width, depth, thickness, height}`, `cj_parent_wall=<WallSurface UUID>`. LOD_3_Installations collection'ına link edilir .

***

## Aşama 2: Railing ve Cantilever Tipleri (2-3 gün)

### Kullanıcı hikayesi

Kullanıcı slab tipini kullandı ama küpeşte eklemek istiyor. "Slab + Railing" tipini seçiyor, railing_type dropdown'ından "Vertical Bars" seçiyor, railing_height=1.0m ayarlıyor. Preview'da slab + dikey barlar görüyor. Cantilever tipinde ise slab'ın altında üçgen bracket görüyor .

### Teknik mimari

Üç railing fonksiyonu her biri ayrı `bmesh` geometrisi üretir:

- **Vertical bars**: `n_bars = int(width / bar_spacing)` adet dikey box (cylinder yerine performans için). Bar çapı 0.04m, aralık 0.15m. Üstte yatay handrail (0.05m kalınlığında). Barlar slab'ın ön kenarında yer alır 
- **Horizontal bars**: 3 adet yatay bar, railing_height boyunca eşit aralıklı. Her bar width boyunca uzanır 
- **Glass panel**: Tek ince solid box (panel_thickness=0.01m). Cam material alır: `Principled BSDF` ile transmission=1.0, roughness=0.0, ior=1.45 

`SlabRailingProvider` kompozit çalışır: önce `SlabProvider` ile slab üretir, sonra railing fonksiyonu ile küpeşte geometrisini aynı bmesh'e ekler. Material atama commit sırasında yapılır — glass panel için `CJ_Glass`, metal barlar için `CJ_Metal` (metallic=0.8, roughness=0.3) .

Cantilever bracket: her 0.5m'de bir tekrarlanan üçgen destek. Profil: wall'da başlar, slab'ın ön kenarına gider. Her bracket için küçük box (0.04m genişliğinde) .

N-panel UI'da `cj_balcony_type` enum'una göre parametre slider'ları dinamik olarak açılır. Loggia tipi seçildiğinde "Note: Semantic-only, no physical cut" info mesajı gösterilir .

***

## Aşama 3: Copy-Paste ve Alignment Sistemi (2-3 gün)

### Kullanıcı hikayesi

Kullanıcı balkonu yerleştirdikten sonra aynı binanın diğer katlarına aynı balkonu koymak istiyor. Balkonu seçip "Copy" diyor, hedef wall face'a gidip "Paste" diyor. Paste modal operator'ü başlıyor — mouse wall face üzerinde hareket ettikçe balkon preview'i gösteriliyor, komşu balkonlarla alignment ve çakışma kontrolü yapılıyor. Alt kenarlar aynı seviyede ise yeşil yatay çizgi, iki komşu arasındaki mesafe eşitse yeşil dimension çizgisi, çakışma varsa kırmızı overlay. Shift ile snap kapatılır, Tab ile anchor köşesi değiştirilir .

### Teknik mimari

**Balkon clipboard**: geometri kopyalanmaz, sadece parametreler kopyalanır (`template` + `params` dict). Hedef wall'da aynı parametrelerle geometri yeniden üretilir. Bu, farklı wall normallerine otomatik uyum sağlar .

**Paste modal operator — mousemove mantığı**: raycast → wall bul → WallCoordinateSystem hesapla → mouse world position'ı wall local'a çevir → anchor offset hesapla → snap hesapla (u ve v eksenlerinde ayrı ayrı) → wall origin'i mouse pozisyonuna kaydır → preview geometri üret → çakışma kontrolü yap .

**Snap hesaplama**: her eksende yalnızca en iyi aday seçilir. u ekseninde komşunun sol/sağ/merkez kenarı ile preview'in sol/sağ/merkez kenarı arasındaki min mesafe hesaplanır. Tolerans: `abs(distance) < 0.10m` VE `screen_distance < 12px`. Snap aktif olduğunda preview'in ilgili ekseni aday değere sabitlenir .

**Equal spacing detection**: iki komşu balkon arasındaki gap hesaplanır. Sol gap ve sağ gap arasındaki fark ±5cm'den küçükse mesafe çizgileri yeşile döner .

**Çakışma kontrolü**: AABB (Axis-Aligned Bounding Box) 2D dikdörtgen çakışma testi. Çakışma varsa preview kırmızı olur ve commit engellenir .

**GPU overlay**: `gpu.shader.from_builtin('3D_UNIFORM_COLOR')` + `batch_for_shader` ile şeffaf polygon çizimi. Snap guide çizgileri yeşil, çakışma durumu kırmızı. Mesafe etiketleri `blf` ile screen-space'de çizilir .

**Anchor köşe sistemi**: Tab ile 3 mod arasında geçiş: alt-sol, alt-orta, alt-sağ. Anchor değiştikçe preview'in mouse'a bağlı köşesi değişir .

***

## Aşama 4: Loggia Semantic-Only (1 gün)

### Kullanıcı hikayesi

Kullanıcı içe gömülü balkon (loggia) eklemek istiyor. "Loggia" tipini seçiyor. Info mesajı çıkar: "Loggia will be created as BuildingInstallation (semantic-only). Wall solid geometry will not be modified." Preview'da loggia'nın outline'ı wall yüzeyinde gösteriliyor. Sol tık ile commit. Wall solid geometrisine hiçbir şey yapılmaz .

### Teknik mimari

`LoggiaProvider` geometriyi wall normalinin **negatif** yönünde (içe doğru) üretir. Local koordinatlarda z=-depth kullanılır. Görünür yüzeyler: iç duvar, taban, tavan, sol yan, sağ yan. Arka yüz (wall tarafında) görünmez çünkü wall'un içine gomuludur .

Commit sırasında `cj_balcony_recess: True` custom property yazılır. Export sırasında bu property `True` olan objeler için ek semantic surface'lar üretilir: OuterFloorSurface (taban), OuterCeilingSurface (tavan), WallSurface (yan duvarlar), RailSurface (küpeşte) .

**Kritik nokta**: Bu aşamada boolean yok. Wall solid geometrisi bozulmaz. CityGML/CityJSON semantiği tamamen doğru olur. Görsel olarak wall'da fiziksel delik olmaması MVP için kabul edilebilir — bu senin "içeriye gömülü sistemlerde bina kutlesinin içini oyulması gerekiyor" endişenin çözümüdür. Oyulma işlemi Aşama 6'ya bırakılır .

***

## Aşama 5: Custom Asset Pipeline (2-3 gün)

### Kullanıcı hikayesi

Kullanıcı Blender'da kendi balkonunu modellemiş — karmaşık, süslü küpeşteli, özel bracket'li. Bunu addon'a asset olarak eklemek istiyor. Objeyi seçip "Register as Balcony Asset" butonuna basar, isim girer. Addon objeyi asset olarak işaretler, .blend dosyası olarak asset library dizinine kaydeder. Artık N-panel'de parametrik tiplerle birlikte görünür. Kullanıcı bu asset'i seçip herhangi bir wall face'a yerleştirebilir .

### Teknik mimari

**Asset library yönetimi**: `get_asset_library_dir()` ile `DATAFILES/cityjson_editor/balconies/` dizini oluşturulur. `ensure_asset_library_registered()` Blender preferences'a "CityJSON Balconies" adında asset library kaydı ekler. `register_balcony_asset()` objeyi `asset_mark()` ile işaretler, tag'ler ekler, .blend dosyası olarak kaydeder .

**CustomAssetProvider**: .blend dosyasından mesh yükler, bmesh'e dönüştürür, attachment face normalini kullanarak wall normaline göre rotate eder. Footprint, wall local koordinat sisteminde bounding rect olarak hesaplanır. Böylece alignment sistemi (snap, çakışma kontrolü) custom asset'ler için de aynı şekilde çalışır .

**Attachment face otomatik tespiti**: objenin tüm face normallerini world space'e dönüştürür, wall normalinin tersi ile dot product hesaplar, en yüksek dot product'a sahip face'i "attachment face" olarak seçer. Bu face'in normali custom property olarak saklanır .

**Birleşik liste**: `get_available_balconies()` hem `PROVIDER_REGISTRY`'den parametrik tipleri hem de asset library dizinindeki .blend dosyalarını tarar ve tek liste döndürür. Her entry bir `BalconyProvider` instance'ı içerir .

***

## Aşama 6 (Opsiyonel): Loggia Boolean Recess (3-5 gün)

### Kullanıcı hikayesi

Kullanıcı loggia'yı semantic-only olarak kullandı ama wall'da fiziksel delik de istiyor. Loggia objesini seçip "Create Physical Recess" butonuna basıyor. Addon wall solid objesine boolean modifier ekliyor (apply etmeden — non-destructive). Cutter objeyi loggia'nın footprint'ine göre oluşturuyor .

### Teknik mimari

Cutter box: loggia footprint'inden 0.01m daha büyük her yönde (co-planar face sorununu önlemek için). Cutter, wall normalinin negatif yönünde loggia derinliği kadar uzanır. Boolean modifier: `operation=DIFFERENCE`, `solver=EXACT` (en güvenilir solver). Cutter objesi `display_type='WIRE'` ve `hide_render=True` olarak ayarlanır .

Boolean risk yönetimi:

| Risk | Çözüm |
|---|---|
| Co-planar faces | Cutter'ı 0.01m offset ile yerleştir |
| Non-manifold wall | Wall solid kontrolü: bmesh manifold check |
| Performans | EXACT solver kullan, büyük mesh'lerde uyarı ver |
| Modifier stack | Non-destructive: modifier apply edilmez, istenirse kaldırılır |

Bu aşama opsiyoneldir — atlanırsa sistem hala tam çalışır. Boolean en büyük teknik risktir ve sadece kullanıcı fiziksel delik istediğinde aktive edilir .

***

## Zaman Çizelgesi

| Aşama | Süre | Kümülatif | Boolean | Risk |
|---|---|---|---|---|
| 1: Parametrik Slab | 1-2 gün | 1-2 gün | Yok | Düşük |
| 2: Railing + Cantilever | 2-3 gün | 3-5 gün | Yok | Düşük |
| 3: Copy-Paste + Alignment | 2-3 gün | 5-8 gün | Yok | Orta |
| 4: Loggia Semantic-Only | 1 gün | 6-9 gün | Yok | Düşük |
| 5: Custom Asset Pipeline | 2-3 gün | 8-12 gün | Yok | Orta |
| 6: Loggia Boolean (opsiyonel) | 3-5 gün | 11-17 gün | Var | Yüksek |

**MVP: Aşama 1-4 (6-9 gün) — Boolean yok, tüm temel balkon tipleri çalışır**
**Full sistem: Aşama 1-5 (8-12 gün) — Custom asset desteği dahil**
**Boolean dahil: Aşama 1-6 (11-17 gün) — Loggia'da fiziksel delik**
