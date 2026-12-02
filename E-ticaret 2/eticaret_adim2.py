"""
Yapay Zeka Destekli E-Ticaret - 2. Adim
Sepet motoru (app.js), cart.html ve checkout.html dosyalarini tek Gemini istegiyle
uretir, ayristirir ve 1. adimda uretilen sayfalara entegre eder.

Bu dosyayi 1. adimin proje klasorune (products.json, index.html... olan yer) koyup calistirin:
    python eticaret_adim2.py
    python -m http.server 8000
"""

import os
import re
import shutil
import sys

import google.generativeai as genai

API_ANAHTARI = os.environ.get("GEMINI_API_KEY", "GEMINI_API_ANAHTARINIZI_BURAYA_YAZIN")
genai.configure(api_key=API_ANAHTARI)
model = genai.GenerativeModel(model_name="gemini-3.5-flash-lite")

ONCEKI_SAYFALAR = ["index.html", "product.html", "contact.html"]

AYIRACLAR = {
    "===APP.JS===": "app.js",
    "===CART.HTML===": "cart.html",
    "===CHECKOUT.HTML===": "checkout.html",
}


# ---------------------------------------------------------------------------
# 1. 1. ADIMDAN TASARIM BAGLAMINI CIKARMA
# ---------------------------------------------------------------------------
def dosya_oku(yol: str) -> str:
    with open(yol, "r", encoding="utf-8") as f:
        return f.read()


def ilk_eslesme(desen: str, metin: str, bayrak=re.DOTALL | re.IGNORECASE) -> str:
    m = re.search(desen, metin, bayrak)
    return m.group(0) if m else ""


def tasarim_baglami_cikar(html: str) -> dict:
    """index.html icinden navbar, footer, CSS ve font bilgisini ceker."""
    nav = ilk_eslesme(r"<header\b.*?</header>", html) or ilk_eslesme(r"<nav\b.*?</nav>", html)
    footer = ilk_eslesme(r"<footer\b.*?</footer>", html)
    stil = ilk_eslesme(r"<style\b.*?</style>", html)
    fontlar = re.findall(r'<link[^>]+fonts\.googleapis[^>]+>', html, flags=re.IGNORECASE)
    return {
        "navbar": nav,
        "footer": footer,
        "css": stil[:9000],  # token tasarrufu icin kisaltilir
        "font_linkleri": "\n".join(fontlar),
    }


def sistem_mesaji_olustur(baglam: dict) -> str:
    return f"""
Sen kidemli bir e-ticaret on yuz gelistiricisisin. Mevcut bir e-ticaret sitesine sepet motoru,
kupon sistemi ve odeme akisi ekleyeceksin. SIFIRDAN YENI TASARIM URETME: asagidaki mevcut
sitenin renk paletini (CSS degiskenleri), font ailesini, navbar ve footer HTML yapisini AYNEN kullan.

# MEVCUT SITENIN TASARIM BAGLAMI
## Font linkleri (head icine aynen ekle)
{baglam['font_linkleri'] or '(yok)'}

## Mevcut CSS (renk, font, buton, kart stillerini yeniden kullan)
{baglam['css'] or '(bulunamadi)'}

## Mevcut NAVBAR (aynen kopyala; sepet rozeti id="sepet-sayac" kalmali)
{baglam['navbar'] or '(bulunamadi - temaya uygun bir navbar yaz, id="sepet-sayac" rozeti olsun)'}

## Mevcut FOOTER (aynen kopyala)
{baglam['footer'] or '(bulunamadi - temaya uygun bir footer yaz)'}

# CIKTI BICIMI (KESIN KURAL)
Yanitin YALNIZCA su 3 ayirac etiketini bu sirayla icermeli, her biri kendi satirinda:
===APP.JS===
===CART.HTML===
===CHECKOUT.HTML===
Etiketlerin altina dosyanin ham icerigi gelir. Etiketler disinda aciklama/yorum yazma.
Markdown kod blogu isaretleri (```js, ```html, ```) KULLANMA.
Harici kutuphane/CDN kullanma (font linkleri haric). Arayuz metinleri Turkce. Kodlar eksiksiz ve
calisir olmali, yer tutucu birakma. Kullanici girdisini DOM'a yazarken textContent kullan veya kacisla.

# 1) app.js (Ortak Sepet & Durum Motoru)
Tum sayfalarda <script src="app.js"></script> ile yuklenir (body sonunda). Icerigi:
- localStorage anahtari: "eticaret_sepet". Deger: [{{id, ad, fiyat, gorsel, adet, stok}}] JSON dizisi.
  Tum okuma/yazma try/catch icinde; bozuk veri durumunda bos dizi don.
- Eski surum uyumlulugu: 1. adim sayfalari "sepet" anahtarini kullanmis olabilir. Sayfa yuklenince
  "sepet" anahtarinda veri varsa ([{{id, adet}}] veya benzeri) products.json ile eslestirip
  "eticaret_sepet"e tasi, sonra eski anahtari sil.
- Global fonksiyonlar (window'a ata): sepeteEkle(urun, adet), adetDegistir(id, delta),
  urunuSil(id), sepetiTemizle(), sepetiGetir(), sepetToplamAdet().
  * sepeteEkle: urun sepette varsa adedi artirir; toplam adet ASLA stok'u asmaz (asarsa sinira
    sabitle ve "Stok siniri" uyari toast'u goster). Eklenince "Urun sepete eklendi!" toast'u.
  * adetDegistir: adet 1'in altina inmez, stoku asmaz.
  * Her degisiklikten sonra rozeti guncelle ve "sepetdegisti" adli bir CustomEvent'i window'a gonder.
- Rozet: #sepet-sayac icerigini toplam adetle guncelle (DOMContentLoaded'da ve her degisiklikte).
  Toplam 0 ise rozeti gizleyebilirsin.
- Toast: sag ustte sabit konumlu, 3 saniye gorunup kaybolan bildirim (CSS'i JS ile bir <style>
  etiketi olarak enjekte et ki her sayfada calissin; mevcut sitenin renklerini kullan).
- 1. adim sayfalariyla otomatik baglanti (ONEMLI): Mevcut index.html ve product.html'deki
  "Sepete Ekle" butonlari eski kod ile calisiyor olabilir. app.js, document uzerinde
  CAPTURE asamasinda (addEventListener('click', fn, true)) bir tiklama dinleyicisi kurmali:
  * Tiklanan oge (closest('button, a')) metni "Sepete Ekle" iceriyorsa ve sayfa cart.html /
    checkout.html DEGILSE: event.preventDefault(), event.stopImmediatePropagation() cagir
    (eski dinleyiciler calismasin, cift ekleme olmasin).
  * Urun kimligini bul: (a) butonda data-id / data-urun-id varsa onu kullan; (b) yoksa butonun
    en yakin kart/kapsayicisi icindeki href'inde "product.html?id=" gecen linkten id'yi al;
    (c) yoksa sayfa product.html ise URLSearchParams ile id'yi al.
  * products.json'u fetch ile (bir kez, onbellekleyerek) oku, id'ye gore urunu bul ve
    {{id, ad, fiyat, gorsel, stok}} ile sepeteEkle(urun, adet) cagir.
  * Adet: sayfa product.html ise adet secicinin degerini kullan (id veya class'inda
    "adet", "qty" ya da "quantity" gecen input'un value'su ya da elemanin textContent'i;
    bulunamazsa 1). Ana sayfada adet 1'dir.
  * Stok 0 ise ekleme, "Tukendi" toast'u goster.
- Yardimci: window.paraBicimle(sayi) -> "1.234,50 TL" bicimi (toLocaleString('tr-TR')).
- Kupon ve hesaplama yardimcilari da app.js'de olsun ki cart ve checkout ortak kullansin:
  * window.KUPONLAR = {{ "OGRENCI20": {{tip:"yuzde", deger:20}}, "HOSGELDIN100": {{tip:"sabit", deger:100}} }}
  * window.kuponUygula(kod, araToplam): kod buyuk/kucuk harf duyarsiz; gecerliyse
    {{gecerli:true, kod, indirim}} (indirim ara toplami asamaz), degilse {{gecerli:false, indirim:0}}.
  * window.sepetOzetiHesapla(): aktif kuponu (localStorage "eticaret_kupon") okuyup
    {{araToplam, indirim, kargo, kdv, genelToplam, kupon}} dondurur.
    Kurallar: indirimli tutar = araToplam - indirim; kargo = indirimli tutar > 1500 ise 0, degilse 75
    (sepet bos ise 0); KDV = indirimli tutarin %20'si (fiyatlar KDV haric kabul edilir, genel
    toplama EKLENIR); genelToplam = indirimli tutar + kargo + kdv. Sonuclari 2 ondalikla yuvarla.

# 2) cart.html (Sepetim & Kupon Sistemi)
- Mevcut navbar/footer/tasarimla birebir uyumlu; head'de viewport meta, mobil uyumlu (tablo mobilde
  kart/blok gorunumune donusebilir). </body> oncesinde <script src="app.js"></script> + sayfa scripti.
- Dinamik sepet tablosu: gorsel, ad, birim fiyat, (- / +) adet kontrolu (adetDegistir), satir toplami,
  sil butonu (urunuSil). Sepet bossa "Sepetiniz su an bos" mesaji ve index.html'e "Alisverise Don" butonu;
  bos sepette ozet karti ve odeme butonu gizlenir.
- Kupon alani + "Uygula" butonu: gecerli kod "OGRENCI20" (%20) veya "HOSGELDIN100" (100 TL).
  Basarili kupon localStorage "eticaret_kupon" anahtarina kaydedilir, yesil onay mesaji ve "Kaldir"
  secenegi gosterilir. Gecersiz kodda KIRMIZI uyari mesaji. Sepet degisince kupon indirimi yeniden hesaplanir.
- Siparis ozeti karti: Ara Toplam, Indirim Tutari, Kargo (1500 TL ustu ucretsiz, altinda 75 TL; "Ucretsiz"
  yazisi), KDV (%20), Genel Toplam; hepsi sepetOzetiHesapla() ile dinamik. "Odemeye Gec" butonu
  checkout.html'e yonlendirir. Degisiklikleri "sepetdegisti" olayini dinleyerek veya kendi
  fonksiyonlarindan sonra yeniden cizerek yansit.

# 3) checkout.html (Odeme & Siparis Onayi)
- Mevcut navbar/footer/tasarimla birebir uyumlu, mobil uyumlu. Sepet bos ise (siparis tamamlanmadiysa)
  cart.html'e yonlendir veya bos uyarisi goster.
- Teslimat formu: Ad Soyad, Telefon (regex ^05\\d{{9}}$, bosluk/tire temizlendikten sonra; ornek 05XX...),
  Il, Ilce, Acik Adres. Hatalar alanin altinda gosterilir.
- Interaktif sanal kredi karti (CSS 3D flip: perspective, transform-style: preserve-3d,
  backface-visibility: hidden):
  * Kart numarasi input'u yazilirken rakam disi karakterleri atar, 16 hane ile sinirlar ve 4'lu
    gruplara boler ("1234 5678 9012 3456"); onizlemede bos kisimlar "#### #### #### ####" gibi gorunur.
  * Kart sahibi ve Son Kullanma Tarihi (AA/YY, otomatik "/" ekleme; ay 01-12 ve gecmis tarih olmamali)
    onizleme kartinda ANLIK guncellenir.
  * CVV input'u focus alinca kart arka yuze doner, blur olunca one doner; CVV 3 hane, onizlemede gosterilir.
  * Kart dogrulamasi: numara 16 hane, sahip adi dolu, SKT gecerli, CVV 3 hane. (Gercek odeme ALINMAZ;
    bu bir simulasyondur, kart bilgilerini hicbir yere kaydetme/gonderme.)
- Yanda siparis ozeti (sepetOzetiHesapla ile).
- "Siparisi Onayla": tum dogrulamalar gecerse (1) rastgele siparis no uret: "#SP-" + yil + "-" +
  4 haneli rastgele sayi, (2) sipariş ozetini degiskene al, (3) sepetiTemizle() ve "eticaret_kupon"u sil,
  (4) ayni sayfada siparis onay fisi goster: siparis no, teslimat bilgileri, urun listesi, ara toplam,
  indirim, kargo, KDV, genel toplam, kart numarasinin yalnizca son 4 hanesi, tesekkur mesaji ve
  "Alisverise Devam Et" butonu. Form ve kart alani gizlenir. Fis gosterilirken sepet bos olsa da
  bos-sepet yonlendirmesi calismamali.
""".strip()


# ---------------------------------------------------------------------------
# 2. AYRISTIRMA
# ---------------------------------------------------------------------------
def kod_isaretlerini_temizle(metin: str) -> str:
    metin = re.sub(r"```(?:json|html|js|javascript)?", "", metin, flags=re.IGNORECASE)
    return metin.strip()


def ciktiyi_ayristir(ham_cikti: str) -> dict:
    desen = "(" + "|".join(re.escape(a) for a in AYIRACLAR) + ")"
    parcalar = re.split(desen, ham_cikti)
    bloklar = {}
    for i in range(1, len(parcalar) - 1, 2):
        bloklar[AYIRACLAR[parcalar[i]]] = kod_isaretlerini_temizle(parcalar[i + 1])
    return bloklar


def bloklari_dogrula(bloklar: dict) -> None:
    eksik = set(AYIRACLAR.values()) - bloklar.keys()
    if eksik:
        raise ValueError(f"Eksik bloklar: {sorted(eksik)} (yanit kesilmis olabilir)")

    gerekli_fonksiyonlar = ["sepeteEkle", "adetDegistir", "urunuSil", "sepetiTemizle", "eticaret_sepet"]
    for ad in gerekli_fonksiyonlar:
        if ad not in bloklar["app.js"]:
            raise ValueError(f"app.js icinde '{ad}' bulunamadi.")

    for sayfa in ("cart.html", "checkout.html"):
        icerik = bloklar[sayfa].lower()
        if "</html>" not in icerik:
            raise ValueError(f"{sayfa} tamamlanmamis gorunuyor (</html> yok).")
        if "sepet-sayac" not in icerik:
            raise ValueError(f"{sayfa} icinde #sepet-sayac rozeti yok.")
    if "OGRENCI20" not in bloklar["app.js"] + bloklar["cart.html"]:
        raise ValueError("OGRENCI20 kuponu uretilen kodda bulunamadi.")


# ---------------------------------------------------------------------------
# 3. ENTEGRASYON
# ---------------------------------------------------------------------------
def dosyalari_kaydet(bloklar: dict) -> None:
    for ad, icerik in bloklar.items():
        with open(ad, "w", encoding="utf-8") as f:
            f.write(icerik)
        print(f"  [OK] {ad} kaydedildi ({len(icerik)} karakter)")


def onceki_sayfalara_bagla() -> None:
    """index/product/contact sayfalarina app.js'i ekler (yedek alarak, tekrar eklemeden)."""
    for sayfa in ONCEKI_SAYFALAR:
        if not os.path.exists(sayfa):
            print(f"  [!] {sayfa} bulunamadi, atlandi.")
            continue
        icerik = dosya_oku(sayfa)
        if 'src="app.js"' in icerik or "src='app.js'" in icerik:
            print(f"  [=] {sayfa} zaten app.js iceriyor.")
            continue
        if not os.path.exists(sayfa + ".bak"):
            shutil.copyfile(sayfa, sayfa + ".bak")
        yeni = icerik.replace("</body>", '<script src="app.js"></script>\n</body>', 1)
        if yeni == icerik:
            print(f"  [!] {sayfa} icinde </body> bulunamadi, elle ekleyin.")
            continue
        # Navbar'daki Sepetim linki ve sepet ikonu cart.html'e gitsin
        with open(sayfa, "w", encoding="utf-8") as f:
            f.write(yeni)
        print(f"  [OK] {sayfa} sayfasina app.js baglandi (yedek: {sayfa}.bak)")


def sepet_linklerini_kontrol_et() -> None:
    """Navbar'da cart.html linki ve sepet rozeti var mi kontrol eder."""
    for sayfa in ONCEKI_SAYFALAR + ["cart.html", "checkout.html"]:
        if not os.path.exists(sayfa):
            continue
        icerik = dosya_oku(sayfa)
        if "cart.html" not in icerik:
            print(f"  [UYARI] {sayfa}: navbar'da cart.html linki bulunamadi; "
                  f"Sepetim linkini/ikonunu cart.html'e yonlendirin.")
        if "sepet-sayac" not in icerik:
            print(f"  [UYARI] {sayfa}: #sepet-sayac rozeti bulunamadi.")


def sepet_linklerini_duzelt() -> None:
    """Eski sayfalardaki Sepetim linkini (href='#' veya bos) cart.html'e cevirir."""
    for sayfa in ONCEKI_SAYFALAR:
        if not os.path.exists(sayfa):
            continue
        icerik = dosya_oku(sayfa)
        yeni = re.sub(
            r'(<a\b[^>]*?href=["\'])(#|)(["\'][^>]*>(?:(?!</a>).)*?sepet(?:im)?)',
            r"\1cart.html\3",
            icerik,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if yeni != icerik:
            with open(sayfa, "w", encoding="utf-8") as f:
                f.write(yeni)
            print(f"  [OK] {sayfa}: bos Sepetim linki cart.html'e yonlendirildi.")


# ---------------------------------------------------------------------------
# 4. ANA AKIS
# ---------------------------------------------------------------------------
def main() -> None:
    if "BURAYA_YAZIN" in API_ANAHTARI:
        sys.exit("Hata: GEMINI_API_KEY ortam degiskenini veya betikteki API anahtarini ayarlayin.")

    if not os.path.exists("index.html"):
        sys.exit("Hata: index.html bulunamadi. Bu betigi 1. adimin proje klasorunde calistirin.")

    baglam = tasarim_baglami_cikar(dosya_oku("index.html"))
    print("1. adim tasarim baglami okundu:",
          f"navbar={'var' if baglam['navbar'] else 'YOK'},",
          f"footer={'var' if baglam['footer'] else 'YOK'},",
          f"css={len(baglam['css'])} karakter")

    sistem_mesaji = sistem_mesaji_olustur(baglam)

    ek_istek = input(
        "Ek isteginiz var mi? (ornegin: 'kart onizlemesi neon mor olsun', bos birakabilirsiniz): "
    ).strip()
    kullanici_talebi = "Yukaridaki kurallara gore app.js, cart.html ve checkout.html dosyalarini uret."
    if ek_istek:
        kullanici_talebi += f"\nEk istek: {ek_istek}"

    MAKS_DENEME = 3
    for deneme in range(1, MAKS_DENEME + 1):
        print(f"\n[{deneme}/{MAKS_DENEME}] Gemini'den yanit bekleniyor...")
        try:
            response = model.generate_content(
                sistem_mesaji + "\n\nKullanici Talebi:\n" + kullanici_talebi,
                generation_config={"temperature": 0.4, "max_output_tokens": 20000},
            )
            bloklar = ciktiyi_ayristir(response.text)
            bloklari_dogrula(bloklar)
        except Exception as hata:
            print(f"  Hata: {hata}")
            continue

        print("\nDosyalar kaydediliyor:")
        dosyalari_kaydet(bloklar)

        print("\n1. adim sayfalari entegre ediliyor:")
        onceki_sayfalara_bagla()
        sepet_linklerini_duzelt()
        sepet_linklerini_kontrol_et()

        print("\nTamamlandi. Simdi: python -m http.server 8000  ->  http://localhost:8000")
        print("Test: 2 urun ekle > F5 > cart.html'de OGRENCI20 > checkout.html'de kart + siparis no.")
        return

    sys.exit("\nHata: Gecerli cikti alinamadi. Tekrar deneyin.")


if __name__ == "__main__":
    main()
