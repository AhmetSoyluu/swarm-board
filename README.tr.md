# Swarm Board · Türkçe kullanım

Claude Code ve Codex için iki ayrı komut. **Swarm** hedefi alır ve bağımsız işleri dağıtır. **Teamwork** kapsamı seninle netleştirir, onayını bekler ve projeyi aşamalara bölerek ilerler.

[English](README.md) · [Pano ve komut satırı](docs/OPERATIONS.md) · [Doğrulama](docs/VERIFICATION.md)

![Belgesel çalışmasının yerel panosu](docs/swarm.png)

## Kurulum

Python 3.10 veya üstü, Git ve kullanacağın istemci gerekli. İstemcide ajan çalıştırma yetkisi bulunmalı. Kurulum mevcut hesapları, modelleri ve genel izin ayarlarını değiştirmez.

1. Terminalde depoyu indir ve değişecek klasörleri gör.

```powershell
git clone https://github.com/AhmetSoyluu/swarm-board.git
Set-Location swarm-board
python install.py --dry-run
```

2. İki istemciye kur ve dosyaları doğrula.

```powershell
python install.py --target both
python install.py --check
python verify_clients.py
```

Yalnızca bir istemci kullanıyorsan ilgili komutlara `--target claude` veya `--target codex` ekle. Bazı sistemlerde `python` yerine `python3` kullanılır. Çalışma zamanı ek Python paketi istemez.

3. Kurulumdan önce aynı adlı bir skill bulunursa içeriğini incele. Eski klasörü yedekleyerek güncellemek için `python install.py --upgrade` çalıştır. Yedek dizini terminalde gösterilir. Güncelleme sonrasında `python install.py --check` ve `python verify_clients.py` komutlarını tekrarla.
4. Yeni sohbette yalnızca `devam` yazarak Teamwork’ü sürdürmek istiyorsan kurulum veya güncelleme sonrasında aşağıdaki adımı uygula. Tek istemci için her komuta `--target claude` veya `--target codex` ekleyebilirsin.

```powershell
python configure_resume.py --dry-run
python configure_resume.py
python configure_resume.py --check
```

Bu adım mevcut içerikleri yedekler. Claude Code’un kullanıcı düzeyindeki `CLAUDE.md` dosyasına ve Codex’in `AGENTS.md` dosyasına birer talimat ekler. Codex’te etkin bir `AGENTS.override.md` varsa onu kullanır. `python configure_resume.py --remove` yalnızca yönetilen talimatı kaldırır. Hesaplar ve genel izinler değişmez.

5. Yeni bir sohbet aç. Aşağıdaki komutları Claude Code veya Codex sohbetine yaz. PowerShell, `$` işaretini değişken olarak işler.

| İstediğin işlem | Claude Code | Codex |
| --- | --- | --- |
| Hemen başlat | `/swarm hedef` | `$swarm hedef` |
| Kapsamı hazırlat | `/teamwork hedef` | `$teamwork hedef` |
| Görevlerin durumuna bak | `/swarm durum` | `$swarm durum` |
| Panoyu aç | `/swarm pano` | `$swarm pano` |
| Projeyi izle | `/teamwork pano` | `$teamwork pano` |
| Kaldığın yerden sürdür | `/teamwork devam` | `$teamwork devam` |

Her iki komutta da `durum`, `pano` ve `devam` çalışır. İngilizce karşılıkları `status`, `board` ve `resume`. Birden fazla çalışman varsa ilgili çalışma klasörünü ve `sw-…` veya `tw-…` kimliğini belirt.

**Tek kelimeyle kurtarma** için 4. adımdan sonra aynı istemcide proje klasörünü aç ve yalnızca `devam` yaz. Yeni sohbet de olur. Başta ve sonda boşluklar ile büyük küçük harf farkı dikkate alınmaz. İstemci bu klasörde ve `teamwork_projects/` altındaki doğrudan çalışma klasörlerinde açık Teamwork kayıtlarını arar. Birden fazla kayıt varsa seçim ister. Hiç yoksa sohbet normal sürer. `list` yalnızca geçerli oturumu gösterir.

[Kurtarma akışı](docs/OPERATIONS.md#resume-and-transfer) yönetici dâhil çalışan veya bekleyen her bağlı yerel ajana ayrı mesaj gönderir. Yanıt verenler görevlerini korur. Kesin erişim hatası alınan ajanın açık işi, dosya sınırları, son teslimi ve FIX notları yeni isimli bir ajana geçer. Zaman aşımı gibi belirsiz durumlarda atama korunur. Haricî Astra ve Neon işleri ayrı kalır. Mevcut kapsam, onay ve son denetimler geçerliliğini korur.

Talimatı kurmadan belirli bir işi sürdürmek için Claude Code’da `/teamwork devam --run <kimlik>`, Codex’te `$teamwork devam --run <kimlik>` kullan. `<kimlik>` yerine özgün `tw-…` değerini yaz. Yerel ajan adresleri ve görev geçmişi bulunabildiği için `.swarm/` klasörünü gizli tut.

## Otomatik görev dağılımı

Claude Code’da `/swarm hedef` veya `/teamwork hedef`, Codex’te `$swarm hedef` veya `$teamwork hedef` yazman yeterli. Codex’te her iki akışın orkestratörü **Astra** (`gpt-6.3-astra`) olur. Her aşamada efor işin ağırlığına göre belirlenir. Kısa bir plan düşük eforla, karmaşık bir plan yüksek eforla yürütülebilir. Orkestratör her alt görevin modelini ve eforunu ayrıca seçer. Ana sohbetin modeli değişmez.

| Görev | Claude Code | Codex |
| --- | --- | --- |
| Biçimlendirme, veri ayıklama ve basit görsel okuma | Haiku | Terra (`gpt-6.1-terra`) |
| Genel üretim ve yaratıcı çalışma | Sonnet | Astra |
| Orkestratör | Proje talimatına göre Opus | Astra |
| Zor karar ve nihai değerlendirme | Opus | Astra |
| Araştırma ve planlama | Orta düzeyden itibaren Neon | Yüksek düzeyden itibaren Neon |
| Teknik uygulama | Astra | Astra |
| Bağımsız doğrulama ve eleştirel inceleme | Astra, Astra çıktılarında ayrı bir Claude ajanı | Neon |
| Neon’un ürettiği işi kontrol etme | Göreve göre bağımsız inceleyici | Ayrı bir Astra ajanı |
| Çözülemeyen anlaşmazlık veya kritik belirsizlik | Proje talimatına göre | Gerektiğinde üçüncü görüş için Sol |
| Yetkilendirilmiş masaüstü işlemi | Astra Computer Use | Astra Computer Use |

Codex’te Neon, paylaşılabilen işleri her efor düzeyinde denetler. Hataları, riskleri ve isteğe bağlı önerileri ayrı bildirir. Teamwork’te doğruluk ve kapsam kontrolü ile uç durum incelemesi iki ayrı Neon oturumunda yürütülür. Neon’un ürettiği işleri bağımsız bir Astra ajanı denetler. Son kanıt kontrolleri Codex içinde kalır.

Önce somut bir testle anlaşmazlığı çözmeye çalışırız. Sol yalnızca çözülemeyen bir uyuşmazlık veya sonucu etkileyen kritik bir belirsizlik için görüş verir. Son kararı Astra kanıtlara göre verir. Eksik veya başarısız bir inceleme açık kalır.

Codex’te hafif işler için Terra kullanılır. Terra kullanılamazsa görevi uygun eforla Astra üstlenir. Yeni ve devam eden işlerde Luna’ya görev verilmez. Astra kullanılamazsa orkestrasyon durur. `durum` çıktısında `required_orchestrator` gereken modeli, `last_orchestrator` son kaydedilen modeli ve eforu gösterir. Claude Code’da yöneticinin her zaman Opus olması ilgili proje talimatına bağlıdır.

Windows’ta ayrı kurulu, güvendiğin `codex-astra` ve `neon-agy` skill’leri varsa uygun işler doğrudan onların betiklerine gider. Bu depo sağlayıcıları veya hesapları kurmaz. Her iki skill tek başına da çalışır. Özel veya dış paylaşıma kapalı işlerde ayrı bir yerel Astra ajanı doğrulama yapar. Neon gereken bir incelemede bağlantı yoksa sistem engeli bildirir. İzin isteyen masaüstü işi ve özellikle istenen bir sağlayıcı sessizce değiştirilmez.

Teamwork, paylaşılabilecek işleri ve sağlayıcıları normal kapsam onayında gösterir. Eski kapsamlar, özel işler ve `demo` ile `benchmark` kipleri dış sağlayıcı kullanmaz. Swarm’da yalnız kendi istemcini kullanmak istersen hedefe “dış sağlayıcı kullanma” ekleyebilirsin. Masaüstü izinleri yine sana aittir. Dosya erişimi için en dar çalışma klasörünü seç. İş kapsamını ve klasör içeriğini ilgili sağlayıcı görebilir.

`python verify_clients.py --hybrid` iki istemcide dört komutun kaydını kontrol eder. Bu işlem model çağırmaz. Ayrıntılar için [görev dağıtımı kılavuzuna](runtime/references/hybrid.md) bak.

## Kopyalayıp dene

**Oyun geliştirme**

```text
/swarm Kendi oyun prototipimin hareket, arayüz ve kayıt sistemini incele. Bağımsız sorunları paralel çöz. Aynı sahneye tek kişi yazsın. Açılış ve kayıt yükleme testlerini ayrı doğrulat.
```

**Photoshop**

```text
$swarm Ürün görsellerimi katalog için hazırla. Kaynakları koru. Maske, renk ve farklı ölçüleri bağımsız kontrol et. Aynı açık Photoshop belgesini tek kişi yönetsin. Son dosyaların boyutlarını ve saydamlıklarını doğrula.
```

**Video**

```text
/teamwork Bu çekimlerden 45 saniyelik bir tanıtım hazırla. Önce anlatı, teslim biçimi, kullanım hakları ve kabul ölçütlerini benimle netleştir. Onaydan sonra kurguyu, ses miksini ve dışa aktarılan videoyu ayrı aşamalarda doğrula.
```

**Derin araştırma**

```text
$teamwork Şehirlerde ısı adası etkisini azaltan yöntemleri karşılaştır. Önce hedef kitleyi ve kaynak ölçütlerini kesinleştirelim. Birincil kaynaklar, bağımsız sayı kontrolü ve açık belirsizlikler istiyorum.
```

Alanlar örnektir. Yeni bir konu için uzmanlıkları, çıktıları ve kontrol yöntemlerini görev belirler. Bir uygulamanın açılması veya bir aracın kullanılması için istemcide o yeteneğin ve gerekli izinlerin bulunması gerekir.

## Swarm nasıl ilerler?

Koordinatör her uzmana hedefi, dokunmaması gereken alanı ve başarı ölçütünü verir. Pano, bağımlılıkları ve ortak dosyaları kontrol eder. Aynı kaynağı yazacak işler sıraya alınır. Üretici ve doğrulayıcı farklı ajanlardır. Doğrulayıcı düzeltme istediğinde iş kanıtıyla tekrar açılır.

Toplam görev ve ajan sayısı için sabit bir tavan yoktur. Aynı anda çalışan ajan sayısını istemci ve kaynaklar belirler. Sırası gelmeyen işler kuyrukta kalır. Neon aynı anda tek hesabı kullanır. Hesap geçişini yalnızca doğrulanmış kota bitiminde Neon’un kendi betiği yönetir. Diğer hatalarda görev durur.

Panoda `@isim`, `@grup` veya `@all` hedeflerine not gönderebilirsin. Koordinatör çalışırken yeni notları ana istemcinin mesaj araçlarıyla iletir. Kapalı bir sohbeti pano kendiliğinden başlatamaz. Yetki ve kapsam onayları ana sohbette kalır.

![Üyeler arasındaki mesajların yönü ve tekrar oynatma](docs/graph.png)

## Teamwork nasıl ilerler?

1. **Kapsam** aşamasında amaç, hedef kitle, gereksinimler, her gereksinimin nasıl doğrulanacağı, kabul ölçütleri ve ayrı proje klasörü belirlenir.
2. **Onay** öncesi `REQUEST.md` dosyasını incele. Değişiklik varsa belirt. Yalnızca son hâlini kabul ettiğinde ana sohbette açıkça onay ver. Kapsam değişirse yeni onay gerekir.
3. **Yürütme** sırasında gözetmen projeyi izler. Her aşamada yeni bir yönetici devralır. Araştırmacılar salt okunur çalışır. Üreticilerin sorumlulukları ayrılır. `PLAN.md` görevleri, `PROGRESS.md` gelişmeleri gösterir.
4. **Denetimde** eleştirmen kapsamı ve doğruluğu inceler, sınayıcı zor durumları dener, denetçi kanıtı ve çalışma kurallarını kontrol eder. Bir bulgu çıkarsa düzeltme yapılır ve aşama yeniden denetlenir.
5. **Son kontrolde** ayrı bir ajan tüm sonucu uçtan uca sınar. Her gereksinim doğrulanmadan çalışma kapanmaz. Denetim dosyalarının içerik özetleri saklanır. Aynı kanıt ikinci kontrol için tekrar kullanılamaz.

![Teamwork kapsamı ve kabul ölçütleri](docs/teamwork.png)

Beş çalışma yolu vardır. Genel projeler, özellikle küçük tutulması istenen tek değişiklik, belge inceleme, matematiksel ispat ve açıkça talep edilen büyük ölçekli ispat araştırması desteklenir.

| Doğrulama düzeyi | Kural |
| --- | --- |
| `development` | Gerçek çıktı ve dürüst doğrulama gerekir. Hazır kütüphaneler kullanılabilir. |
| `demo` | Buna ek olarak ana çözümü kopyalamak, dışarıya devretmek veya test kaynağından beklenen yanıtı çıkarmak yasaktır. |
| `benchmark` | Önceki kuralların yanında çözüm sıfırdan hazırlanır ve yalnızca dilin standart kütüphanesi kullanılır. |

## Ücretsiz yerel önizleme

Depo klasöründe aşağıdaki komutlardan birini çalıştır. Bu örnekler sentetik kayıtlarla açılır ve model çağırmaz.

```powershell
python examples/demo.py --open
python examples/demo.py --teamwork --open
python examples/demo.py --terminal
```

Tarayıcı panosunda `?` kısayolları gösterir. `p` arar, `f` yeni mesajları izler, `j` ve `k` seçim yapar, `z` bölmeyi büyütür. Tarayıcı sunucusunu terminalden Ctrl+C ile kapat. Terminal görünümünden `q` ile çık.

## Veriler ve sınırlar

Windows’ta yeni pano klasörleri proje klasörünün izinlerini devralır. Mevcut klasörlerin izinleri değiştirilmez. Dış sağlayıcılara giden kısa görevler ve yanıt dosyaları `.swarm/` altında tutulur. Projeyi yalnız paylaşmak istediğin kişilerle erişilebilir bir klasörde çalıştır.

- Pano `127.0.0.1` üzerinde çalışır. Özel bağlantıyı paylaşma. Yerel `.swarm/` klasörü çalışma notları, kanıt bağlantıları ve görev kayıtları içerir. Konuşma dökümlerini ve gizli bilgileri ekleme. Bu klasörü Git’e gönderme.
- Ajan çağrıları istemcinin kendi yetkileri ve bütçesiyle yapılır. Sabit bir indirim oranı yoktur. Bağlam paylaşımı tekrarı azaltabilir, gereksiz ajan kullanımı toplam token tüketimini artırabilir.
- Bu bağımsız uyarlamanın panosu tarayıcıda veya terminalde açılır. İstemcinin yerleşik pencereleri ve kısayolları değişmez. Esin kaynakları Google’ın [Swarm](https://antigravity.google/docs/swarm/) ve [Teamwork](https://antigravity.google/docs/teamwork/) belgeleridir.
- Geri almak için açık işleri kapat, kurulu `swarm` ve `teamwork` klasörlerini başka yere taşı ve önceki sürümleri yedekten aynı adlarla geri getir. Kurulu konumlar Claude için `~/.claude/skills` veya `CLAUDE_CONFIG_DIR/skills`, Codex için `~/.agents/skills` altındadır.
