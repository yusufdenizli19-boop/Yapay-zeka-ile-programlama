"""
Yapay Zeka Destekli E-Ticaret Vitrini ve Urun Yonetimi - 1. Adim
Tek bir Gemini API istegiyle products.json, index.html, product.html ve
contact.html dosyalarini uretir, ayristirir, dogrular ve diske kaydeder.

Calistirma:
    pip install google-generativeai
    python eticaret_adim1.py
    python -m http.server 8000   # sonra tarayicida http://localhost:8000
"""

import json
import os
import re
import sys

import google.generativeai as genai

# ---------------------------------------------------------------------------
# 1. API YAPILANDIRMASI
# ---------------------------------------------------------------------------
# Anahtari ortam degiskeninden okumak daha guvenlidir; yoksa asagiya yazin.
API_ANAHTARI = os.environ.get("GEMINI_API_KEY", "GEMINI_API_ANAHTARINIZI_BURAYA_YAZIN")
genai.configure(api_key=API_ANAHTARI)

model = genai.GenerativeModel(model_name="gemini-3.5-flash-lite")

AYIRACLAR = [
    "===PRODUCTS.JSON===",
    "===INDEX.HTML===",
    "===PRODUCT.HTML===",
    "===CONTACT.HTML===",
]

DOSYA_ADLARI = {
    "===PRODUCTS.JSON===": "products.json",
    "===INDEX.HTML===": "index.html",
    "===PRODUCT.HTML===": "product.html",
    "===CONTACT.HTML===": "contact.html",
}

# ---------------------------------------------------------------------------
# 2. SISTEM TALIMATI
# ---------------------------------------------------------------------------
sistem_mesaji = """
Sen kidemli bir e-ticaret on yuz gelistiricisi ve veri mimarisin.
Kullanicinin verdigi magaza konseptine (sektor, marka adi, tema modu, ana renk paleti)
gore TEK BIR YANITTA 4 dosya uret.

# CIKTI BICIMI (KESIN KURAL)
Yanitin YALNIZCA su 4 ayirac etiketini, tam olarak bu sirayla icermelidir:
===PRODUCTS.JSON===
===INDEX.HTML===
===PRODUCT.HTML===
===CONTACT.HTML===
Her etiket kendi satirinda yer alir ve hemen altindan o dosyanin ham icerigi baslar.
Etiketler disinda giris cumlesi, aciklama, yorum veya kapanis metni YAZMA.
Markdown kod blogu isaretleri (```json, ```html, ```) KULLANMA.

# 1) products.json
- Gecerli bir JSON DIZISI olmali; EN AZ 8 FARKLI urun icermeli.
- Urunler magaza konseptiyle uyumlu, en az 3 farkli kategoriye dagilmis olmali.
- Her nesne tam olarak su alanlara sahip olmali:
  {
    "id": 1,                       (sayi, 1'den baslayip artan, benzersiz)
    "ad": "...",
    "kategori": "...",
    "fiyat": 2450,                 (sayi, TL)
    "eski_fiyat": 2900,            (sayi; indirimsiz urunlerde fiyat ile ayni olabilir)
    "stok": 14,                    (tam sayi; en az bir urunde stok 5'ten kucuk olsun)
    "puan": 4.8,                   (0-5 arasi ondalik)
    "gorsel": "https://placehold.co/600x400/ARKAPLAN/YAZIRENGI?text=Urun+Adi",
    "kisa_aciklama": "...",
    "ozellikler": ["...", "...", "..."]
  }
- Gorsel URL'leri urune ozel, placehold.co formatinda olmali (renk kodlari # ISARETSIZ,
  text parametresinde bosluk yerine + kullan, Turkce karakter kullanma).
- JSON'da yorum, sondaki virgul veya tek tirnak OLMAMALI.

# ORTAK TASARIM KURALLARI (3 HTML sayfasi icin)
- Her sayfa bagimsiz, tam bir HTML5 dosyasi olmali: <!DOCTYPE html>, <meta charset="UTF-8">,
  viewport meta etiketi, <title>. CSS ve JavaScript dosya icine gomulu (inline) olmali.
- Uc sayfa AYNI navbar ve footer tasarimini paylasmali (ayni HTML/CSS).
- Navbar: marka logosu/adi, linkler (Ana Sayfa -> index.html, Iletisim -> contact.html,
  Sepetim) ve sag ustte sepet ikonu + canli sayac rozeti (id="sepet-sayac").
- Sepet sayaci localStorage'daki "sepet" anahtarinda saklanan toplam urun adedini gosterir
  ve her sayfa yuklenirken guncellenir. localStorage okuma/yazma try/catch icinde olmali.
- Kullanicinin istedigi tema modu ve renk paletini CSS degiskenleri (:root) ile uygula.
- Mobil uyumlu (responsive) olmali: flexbox/grid ve @media sorgulari, mobilde navbar duzgun gorunmeli.
- Harici kutuphane veya CDN kullanma; sadece saf HTML, CSS, JavaScript (ES6+).
- Arayuz metinleri Turkce olmali. Kullanici girdisini DOM'a eklerken innerHTML yerine
  textContent tercih et veya degerleri kacisla (XSS onlemi).

# 2) index.html (Ana Sayfa & Urun Vitrini)
- Hero banner: kampanya duyurusu, magaza sloganı ve urunlere kaydiran buton.
- Arama kutusu: urun adina gore anlik arama ("input" olayi).
- Kategori filtre butonlari: products.json'daki kategorilerden DINAMIK uretilir
  (basta "Tumu"); aktif buton vurgulanir. Arama ve kategori filtresi birlikte calismali.
- Veriyi fetch('products.json') ile oku; hata olursa kullaniciya mesaj goster.
- Dinamik kart gridi: gorsel, ad, kategori, fiyat (eski fiyat ustu cizili), indirim orani
  rozeti (eski_fiyat > fiyat ise "%X"), stok < 5 ise "Son X urun!" uyarisi, stok 0 ise
  "Tukendi" ve Sepete Ekle pasif, "Detaylar" linki (product.html?id=ID) ve "Sepete Ekle" butonu.
- Sonuc yoksa "Urun bulunamadi" mesaji goster.

# 3) product.html (Urun Detay)
- new URLSearchParams(window.location.search).get('id') ile id'yi al, fetch('products.json')
  icinden ilgili urunu bul. Gecersiz/eksik id ise belirgin bir "Urun bulunamadi" uyarisi
  ve ana sayfaya donus linki goster.
- Buyuk gorsel, kategori etiketi, yildiz puani (ornegin dolu/bos yildiz karakterleriyle),
  eski/yeni fiyat, ozellikler listesi (<ul><li>) ve stok bilgisi.
- Adet secici (- / +): minimum 1, maksimum urunun stok adedi; sinirlarda butonlar pasiflesir.
- "Sepete Ekle": secilen adedi localStorage sepetine ekler (ayni urun varsa adedi artirir,
  toplam adet stogu asmaz), sayaci gunceller ve kullaniciya kisa bir onay mesaji gosterir.

# 4) contact.html (Magaza & Iletisim)
- Bilgi kartlari: kargo suresi, garanti kosullari, musteri memnuniyeti.
- SSS akordeon: EN AZ 4 soru; basliga tiklaninca cevap acilip kapanir
  (button ogeleri ve aria-expanded kullan).
- Iletisim formu: Ad Soyad, E-posta, Konu, Mesaj alanlari. JavaScript dogrulamasi: bos alan
  kontrolu ve e-posta format kontrolu (regex). Hatalar ilgili alanin altinda gosterilir.
  Basarili gonderimde sayfa yenilenmeden tesekkur mesaji goster ve formu temizle.
  (Form sunucuya gonderilmez; novalidate kullan ve submit olayini engelle.)

Tum kodlar eksiksiz, calisir ve kisaltmasiz olmali; "..." veya "buraya ekleyin" gibi
yer tutucu birakma.
""".strip()


# ---------------------------------------------------------------------------
# 3. YARDIMCI FONKSIYONLAR
# ---------------------------------------------------------------------------
def kod_isaretlerini_temizle(metin: str) -> str:
    """```json, ```html ve ``` isaretlerini temizler."""
    metin = re.sub(r"```(?:json|html)?", "", metin, flags=re.IGNORECASE)
    return metin.strip()


def ciktiyi_ayristir(ham_cikti: str) -> dict:
    """Ayirac etiketlerine gore ham ciktiyi {dosya_adi: icerik} sozlugune boler."""
    desen = "(" + "|".join(re.escape(a) for a in AYIRACLAR) + ")"
    parcalar = re.split(desen, ham_cikti)

    bloklar = {}
    # re.split sonucu: [onsoz, etiket1, icerik1, etiket2, icerik2, ...]
    for i in range(1, len(parcalar) - 1, 2):
        etiket = parcalar[i]
        icerik = kod_isaretlerini_temizle(parcalar[i + 1])
        bloklar[DOSYA_ADLARI[etiket]] = icerik
    return bloklar


def json_dogrula(icerik: str) -> list:
    """products.json icerigini dogrular; hata varsa ValueError firlatir."""
    try:
        veri = json.loads(icerik)
    except json.JSONDecodeError as hata:
        raise ValueError(f"products.json gecerli bir JSON degil: {hata}") from hata

    if not isinstance(veri, list):
        raise ValueError("products.json bir JSON dizisi (liste) olmali.")
    if len(veri) < 8:
        raise ValueError(f"En az 8 urun gerekli, uretilen: {len(veri)}")

    zorunlu = {"id", "ad", "kategori", "fiyat", "eski_fiyat", "stok",
               "puan", "gorsel", "kisa_aciklama", "ozellikler"}
    for sira, urun in enumerate(veri, start=1):
        if not isinstance(urun, dict):
            raise ValueError(f"{sira}. kayit bir nesne degil.")
        eksik = zorunlu - urun.keys()
        if eksik:
            raise ValueError(f"{sira}. urunde eksik alanlar: {sorted(eksik)}")
    return veri


def dosyalari_kaydet(bloklar: dict, klasor: str = ".") -> None:
    for dosya_adi, icerik in bloklar.items():
        yol = os.path.join(klasor, dosya_adi)
        with open(yol, "w", encoding="utf-8") as f:
            f.write(icerik)
        print(f"  [OK] {yol} kaydedildi ({len(icerik)} karakter)")


def modelden_uret(magaza_talebi: str) -> str:
    response = model.generate_content(
        sistem_mesaji + "\n\nKullanıcı Mağaza Talebi:\n" + magaza_talebi,
        generation_config={"temperature": 0.4, "max_output_tokens": 16000},
    )
    return response.text


# ---------------------------------------------------------------------------
# 4. ANA AKIS
# ---------------------------------------------------------------------------
def main() -> None:
    if "BURAYA_YAZIN" in API_ANAHTARI:
        sys.exit("Hata: Lutfen GEMINI_API_KEY ortam degiskenini veya betikteki API anahtarini ayarlayin.")

    magaza_talebi = input(
        "E-ticaret mağaza konseptinizi tanımlayın "
        "(sektör, marka adı, tema modu, ana renk paleti): "
    ).strip()
    if not magaza_talebi:
        sys.exit("Hata: Magaza konsepti bos birakilamaz.")

    MAKS_DENEME = 3
    for deneme in range(1, MAKS_DENEME + 1):
        print(f"\n[{deneme}/{MAKS_DENEME}] Gemini'den yanit bekleniyor...")
        try:
            ham_cikti = modelden_uret(magaza_talebi)
        except Exception as hata:  # ag, kota, guvenlik filtresi vb.
            print(f"  API hatasi: {hata}")
            continue

        bloklar = ciktiyi_ayristir(ham_cikti)

        beklenen = set(DOSYA_ADLARI.values())
        eksik_dosyalar = beklenen - bloklar.keys()
        if eksik_dosyalar:
            print(f"  Eksik bloklar: {sorted(eksik_dosyalar)} (yanit kesilmis olabilir)")
            continue

        try:
            urunler = json_dogrula(bloklar["products.json"])
        except ValueError as hata:
            print(f"  Dogrulama hatasi: {hata}")
            continue

        # Dogrulanmis JSON'u girintili ve Turkce karakterleri koruyarak yaz
        bloklar["products.json"] = json.dumps(urunler, ensure_ascii=False, indent=2)

        print("\nDosyalar kaydediliyor:")
        dosyalari_kaydet(bloklar)
        print(f"\nTamamlandi: {len(urunler)} urun uretildi.")
        print("Simdi bu klasorde su komutu calistirin:")
        print("    python -m http.server 8000")
        print("Ardindan tarayicida http://localhost:8000 adresini acin.")
        return

    sys.exit("\nHata: Gecerli bir cikti alinamadi. Konsepti detaylandirip tekrar deneyin.")


if __name__ == "__main__":
    main()
