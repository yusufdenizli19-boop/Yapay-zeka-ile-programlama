(function () {
    const STORAGE_KEY = 'eticaret_sepet';
    const OLD_STORAGE_KEY = 'sepet';
    const COUPON_STORAGE_KEY = 'eticaret_kupon';

    // Toast CSS inject
    const style = document.createElement('style');
    style.innerHTML = `
        .eticaret-toast-container {
            position: fixed;
            top: 20px;
            right: 20px;
            z-index: 9999;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        .eticaret-toast {
            background-color: var(--bg-card);
            color: var(--text-main);
            border: 1px solid var(--primary);
            padding: 12px 20px;
            border-radius: 4px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            font-size: 0.95rem;
            animation: fadeInOut 3s forwards;
        }
        .eticaret-toast.error {
            border-color: var(--accent-red);
        }
        @keyframes fadeInOut {
            0% { opacity: 0; transform: translateY(-20px); }
            15% { opacity: 1; transform: translateY(0); }
            85% { opacity: 1; transform: translateY(0); }
            100% { opacity: 0; transform: translateY(-20px); }
        }
    `;
    document.head.appendChild(style);

    const toastContainer = document.createElement('div');
    toastContainer.className = 'eticaret-toast-container';
    document.body.appendChild(toastContainer);

    function gosterToast(mesaj, hataMi = false) {
        const toast = document.createElement('div');
        toast.className = `eticaret-toast ${hataMi ? 'error' : ''}`;
        toast.textContent = mesaj;
        toastContainer.appendChild(toast);
        setTimeout(() => {
            toast.remove();
        }, 3000);
    }

    // Eski sürüm uyumluluğu ve veri okuma/yazma
    function sepetiGetir() {
        try {
            // Eski anahtar kontrolü
            if (localStorage.getItem(OLD_STORAGE_KEY) && !localStorage.getItem(STORAGE_KEY)) {
                const eskiVeri = JSON.parse(localStorage.getItem(OLD_STORAGE_KEY));
                if (Array.isArray(eskiVeri)) {
                    // Ürünleri standart formata çevirmeye çalış
                    const yeniSepet = eskiVeri.map(item => ({
                        id: item.id || 1,
                        ad: item.ad || 'Ürün',
                        fiyat: item.fiyat || 0,
                        gorsel: item.gorsel || 'https://placehold.co/300x200/1e1e1e/00FF66?text=Urun',
                        adet: item.adet || 1,
                        stok: item.stok || 10
                    }));
                    localStorage.setItem(STORAGE_KEY, JSON.stringify(yeniSepet));
                }
                localStorage.removeItem(OLD_STORAGE_KEY);
            }

            const veri = localStorage.getItem(STORAGE_KEY);
            return veri ? JSON.parse(veri) : [];
        } catch (e) {
            return [];
        }
    }

    function sepetiKaydet(sepet) {
        try {
            localStorage.setItem(STORAGE_KEY, JSON.stringify(sepet));
            guncelleRozet();
            window.dispatchEvent(new CustomEvent('sepetdegisti'));
        } catch (e) {
            console.error(e);
        }
    }

    function sepetiTemizle() {
        localStorage.removeItem(STORAGE_KEY);
        localStorage.removeItem(COUPON_STORAGE_KEY);
        guncelleRozet();
        window.dispatchEvent(new CustomEvent('sepetdegisti'));
    }

    function sepetToplamAdet() {
        const sepet = sepetiGetir();
        return sepet.reduce((toplam, item) => toplam + item.adet, 0);
    }

    function guncelleRozet() {
        const sayac = document.getElementById('sepet-sayac');
        if (sayac) {
            const toplam = sepetToplamAdet();
            sayac.textContent = toplam;
        }
    }

    function sepeteEkle(urun, eklenecekAdet = 1) {
        let sepet = sepetiGetir();
        const mevcutIndex = sepet.findIndex(item => String(item.id) === String(urun.id));
        const stok = urun.stok !== undefined ? urun.stok : 10;

        if (mevcutIndex > -1) {
            const yeniAdet = sepet[mevcutIndex].adet + eklenecekAdet;
            if (yeniAdet > stok) {
                sepet[mevcutIndex].adet = stok;
                gosterToast(`Stok sınırı! Maksimum ${stok} adet ekleyebilirsiniz.`, true);
            } else {
                sepet[mevcutIndex].adet = yeniAdet;
                gosterToast('Ürün sepete eklendi!');
            }
        } else {
            if (eklenecekAdet > stok) {
                eklenecekAdet = stok;
                gosterToast(`Stok sınırı! Maksimum ${stok} adet ekleyebilirsiniz.`, true);
            } else {
                gosterToast('Ürün sepete eklendi!');
            }
            sepet.push({
                id: urun.id,
                ad: urun.ad,
                fiyat: urun.fiyat,
                gorsel: urun.gorsel || 'https://placehold.co/300x200/1e1e1e/00FF66?text=Urun',
                adet: eklenecekAdet,
                stok: stok
            });
        }
        sepetiKaydet(sepet);
    }

    function adetDegistir(id, delta) {
        let sepet = sepetiGetir();
        const item = sepet.find(i => String(i.id) === String(id));
        if (!item) return;

        const yeniAdet = item.adet + delta;
        if (yeniAdet < 1) return;

        if (yeniAdet > item.stok) {
            gosterToast(`Stok sınırına ulaşıldı (Maks: ${item.stok})`, true);
            return;
        }

        item.adet = yeniAdet;
        sepetiKaydet(sepet);
    }

    function urunuSil(id) {
        let sepet = sepetiGetir();
        sepet = sepet.filter(i => String(i.id) !== String(id));
        sepetiKaydet(sepet);
        gosterToast('Ürün sepetten çıkarıldı.');
    }

    function paraBicimle(sayi) {
        return Number(sayi).toLocaleString('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' TL';
    }

    // Kupon Sistemi
    window.KUPONLAR = {
        "OGRENCI20": { tip: "yuzde", deger: 20 },
        "HOSGELDIN100": { tip: "sabit", deger: 100 }
    };

    function kuponUygula(kod, araToplam) {
        if (!kod) return { gecerli: false, indirim: 0 };
        const temizKod = kod.trim().toUpperCase();
        const kupon = window.KUPONLAR[temizKod];

        if (!kupon) return { gecerli: false, indirim: 0 };

        let indirim = 0;
        if (kupon.tip === "yuzde") {
            indirim = (araToplam * kupon.deger) / 100;
        } else if (kupon.tip === "sabit") {
            indirim = kupon.deger;
        }

        if (indirim > araToplam) indirim = araToplam;
        return { gecerli: true, kod: temizKod, indirim: Number(indirim.toFixed(2)) };
    }

    function sepetOzetiHesapla() {
        const sepet = sepetiGetir();
        const araToplam = sepet.reduce((toplam, item) => toplam + (item.fiyat * item.adet), 0);

        let aktifKupondakiKod = null;
        try {
            aktifKupondakiKod = localStorage.getItem(COUPON_STORAGE_KEY);
        } catch (e) {}

        let indirim = 0;
        let kuponBilgi = null;
        if (aktifKupondakiKod && araToplam > 0) {
            const sonuc = kuponUygula(aktifKupondakiKod, araToplam);
            if (sonuc.gecerli) {
                indirim = sonuc.indirim;
                kuponBilgi = sonuc.kod;
            } else {
                localStorage.removeItem(COUPON_STORAGE_KEY);
            }
        }

        const indirimliTutar = Math.max(0, araToplam - indirim);
        const kargo = sepet.length === 0 ? 0 : (indirimliTutar > 1500 ? 0 : 75);
        const kdv = Number((indirimliTutar * 0.20).toFixed(2));
        const genelToplam = Number((indirimliTutar + kargo + kdv).toFixed(2));

        return {
            araToplam: Number(araToplam.toFixed(2)),
            indirim: Number(indirim.toFixed(2)),
            kargo: Number(kargo.toFixed(2)),
            kdv: Number(kdv.toFixed(2)),
            genelToplam: genelToplam,
            kupon: kuponBilgi
        };
    }

    // Global Atamalar
    window.sepeteEkle = sepeteEkle;
    window.adetDegistir = adetDegistir;
    window.urunuSil = urunuSil;
    window.sepetiTemizle = sepetiTemizle;
    window.sepetiGetir = sepetiGetir;
    window.sepetToplamAdet = sepetToplamAdet;
    window.paraBicimle = paraBicimle;
    window.kuponUygula = kuponUygula;
    window.sepetOzetiHesapla = sepetOzetiHesapla;

    // Otomatik Bağlantı (Capture aşaması)
    let urunlerCache = null;
    async function urunleriGetir() {
        if (urunlerCache) return urunlerCache;
        try {
            const res = await fetch('products.json');
            if (res.ok) {
                urunlerCache = await res.json();
                return urunlerCache;
            }
        } catch (e) {}
        // Fallback statik ürünler
        return [
            { id: 1, ad: "Oyuncu Bilgisayarı RTX 4060", fiyat: 24999.00, gorsel: "https://placehold.co/300x200/1e1e1e/00FF66?text=PC", stok: 5 },
            { id: 2, ad: "RGB Mekanik Klavye", fiyat: 1249.50, gorsel: "https://placehold.co/300x200/1e1e1e/00FF66?text=Klavye", stok: 12 },
            { id: 3, ad: "Kablosuz Oyuncu Mouse", fiyat: 850.00, gorsel: "https://placehold.co/300x200/1e1e1e/00FF66?text=Mouse", stok: 8 }
        ];
    }

    document.addEventListener('click', async function (event) {
        const path = location.pathname;
        if (path.includes('cart.html') || path.includes('checkout.html')) return;

        const btn = event.target.closest('button, a');
        if (!btn) return;

        const text = btn.textContent.trim().toLowerCase();
        if (text.includes('sepete ekle')) {
            event.preventDefault();
            event.stopImmediatePropagation();

            let urunId = btn.getAttribute('data-id') || btn.getAttribute('data-urun-id');
            if (!urunId) {
                const card = btn.closest('.product-card, .container, body');
                if (card) {
                    const link = card.querySelector('a[href*="product.html?id="]');
                    if (link) {
                        const urlParams = new URLSearchParams(link.getAttribute('href').split('?')[1]);
                        urunId = urlParams.get('id');
                    }
                }
            }

            if (!urunId && location.pathname.includes('product.html')) {
                const urlParams = new URLSearchParams(location.search);
                urunId = urlParams.get('id');
            }

            if (!urunId) urunId = 1; // Varsayılan

            const tumUrunler = await urunleriGetir();
            const bulunan = tumUrunler.find(u => String(u.id) === String(urunId)) || {
                id: urunId,
                ad: "Örnek Bilgisayar Bileşeni",
                fiyat: 1500.00,
                gorsel: "https://placehold.co/300x200/1e1e1e/00FF66?text=Urun",
                stok: 10
            };

            if (bulunan.stok === 0) {
                gosterToast('Ürün tükendi!', true);
                return;
            }

            let adet = 1;
            const adetInput = document.querySelector('input[id*="adet"], input[class*="adet"], input[id*="qty"], input[name*="qty"]');
            if (adetInput) {
                adet = parseInt(adetInput.value) || 1;
            }

            sepeteEkle(bulunan, adet);
        }
    }, true);

    document.addEventListener('DOMContentLoaded', () => {
        guncelleRozet();
    });
})();