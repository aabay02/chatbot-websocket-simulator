# 🤖 Chatbot Conversation Simulator

**AI destekli WebSocket chatbot test ve analiz sistemi**

Web sitelerindeki chatbot'larla gerçek zamanlı bağlantı kurarak, AI ile doğal konuşmalar simüle eder ve detaylı performans analizi yapar.

## ✨ Özellikler

- 🔌 **WebSocket Desteği** - Gerçek zamanlı chatbot bağlantıları
- 🎭 **AI Konuşma Simülasyonu** - Gemini AI ile doğal kullanıcı davranışı
- 🔍 **Palmate.ai Entegrasyonu** - Özel Palmate sistemi desteği
- 📊 **Detaylı Performans Analizi** - AI destekli kalite değerlendirmesi
- 🌍 **Çok Dil Desteği** - Otomatik dil tespiti (Türkçe/İngilizce)
- 📁 **JSON Çıktı** - Strukturize raporlama ve analiz
- ⚙️ **Konfigürasyonla Özelleştirme** - Esnek test senaryoları
- 🚀 **Multi-turn Konuşmalar** - Uzun süreli etkileşim desteği

## 🛠️ Teknoloji Yığını

- **Python 3.8+** - Ana programlama dili
- **WebSockets** - Gerçek zamanlı iletişim
- **Gemini AI** - Konuşma simülasyonu ve analiz
- **Async/Await** - Yüksek performanslı asenkron işleme

## 📦 Kurulum

### 1. Repository'yi İndirin
```bash
git clone <repository-url>
cd Chatbot
```

### 2. Python Bağımlılıklarını Yükleyin
```bash
pip install -r requirements.txt
```

### 3. Gemini API Anahtarı Ayarlayın
```bash
# Windows
set GEMINI_API_KEY=your_api_key_here

# Linux/Mac  
export GEMINI_API_KEY=your_api_key_here
```

### 4. Projeyi Çalıştırın
```bash
# Belirli senaryo ile test edin
python main.py --scenario "genel_bilgi"

# Tüm senaryoları çalıştırın
python main.py --all
```

## 🚀 Kullanım

### Komut Satırı Parametreleri
- `--scenario, -s`: Çalıştırılacak belirli senaryo adı
- `--all, -a`: Tüm mevcut senaryoları çalıştır
- `--gemini-key`: Gemini API anahtarı (veya `GEMINI_API_KEY` ortam değişkeni)

## 🎯 Test Senaryoları

### Mevcut Senaryolar
Proje 39 farklı Türkçe test senaryosu içerir:
- **Turizm & Bilgi**: `istanbul_gezilecek_yerler`, `ucak_bileti_fiyatlari`, `konaklama_onerileri`
- **Müşteri Hizmetleri**: `sikayet_bildirimi`, `rezervasyon_iptali`, `odeme_problemi`
- **Teknik Destek**: `uygulama_sorunu`, `mobil_uygulama`, `web_sitesi_hata`
- **Genel Sorular**: `genel_bilgi`, `hizmet_saatleri`, `iletisim_bilgileri`

Tam liste için `scenarios.json` dosyasına bakın.

### Özel Senaryo Oluşturma
`scenarios.json` dosyasını düzenleyin:
```json
{
  "my_scenario": {
    "id": "my_scenario",
    "name": "Özel Test Senaryom",
    "description": "Kişiselleştirilmiş chatbot test senaryosu",
    "initial_message": "Merhaba, yardıma ihtiyacım var",
    "expected_outcome": "Faydalı yanıt alındı",
    "max_turns": 10
  }
}
```

### Çıktı Klasörleri
- `conversations/` - Konuşma kayıtları (JSON)
- `reports/` - Analiz raporları ve özetler
- `logs/` - Detaylı sistem logları

### Örnek Sonuç
```json
{
  "scenario_name": "customer_support",
  "url": "https://example.com/chat",
  "success": true,
## 📊 Sonuçlar ve Raporlar

Her test çalıştırmasından sonra aşağıdaki çıktıları alırsınız:

### JSON Raporu
```json
{
  "scenario": {
    "id": "genel_bilgi",
    "name": "Genel Bilgi Testi"
  },
  "conversation": {
    "messages": [...],
    "total_messages": 8,
    "conversation_duration": "45.2 seconds"
  },
  "analysis": {
    "overall_score": 8.5,
    "response_quality": 9.0,
    "relevance_score": 8.0,
    "language": "Turkish",
    "detected_language": "tr"
  }
}
```

### Konsol Çıktısı
- 📊 **Gerçek Zamanlı İlerleme** - Mesaj alışverişleri
- 🎯 **Performans Metrikleri** - Yanıt süreleri ve kalite skorları
- 🔍 **Detaylı Analiz** - AI destekli değerlendirme

## 🔧 Konfigürasyon

`src/config.py` dosyasında ayarları özelleştirin:

### WebSocket Ayarları
```python
WEBSOCKET_CONFIG = {
    "origin": "https://test.palmate.ai",
    "timeout": 30,
    "additional_headers": {
        "User-Agent": "Mozilla/5.0..."
    }
}
```

### AI Analiz Ayarları  
```python
AI_CONFIG = {
    "model_name": "gemini-1.5-flash",
    "max_conversation_turns": 20,
    "response_timeout": 10
}
```

## 🧪 Örnek Kullanımlar

### Belirli Senaryo Testi
```bash
python main.py --scenario "istanbul_gezilecek_yerler"
```

### Çoklu Senaryo Batch Testi
```bash
python main.py --all
```

### Proje Yapısı
```
chatbot-simulator/
├── .github/copilot-instructions.md
├── .gitignore
├── config.json
├── main.py                      # Ana giriş noktası
├── README.md
├── requirements.txt
├── scenarios.json              # Test senaryoları
└── src/
    ├── conversation_analyzer.py # AI destekli analiz
    ├── config.py               # Konfigürasyon yönetimi
    ├── websocket_simulator.py  # WebSocket simülatörü
    └── __init__.py
```

## 🛠️ Geliştirme ve Özelleştirme

### Yeni Senaryo Ekleme
`scenarios.json` dosyasına yeni senaryo ekleyin ve sisteminizi test edin.

### AI Analiz Prompt'larını Özelleştirme  
`src/analyzer.py` içinde `_create_analysis_prompt()` fonksiyonunu özelleştirin.

### WebSocket Endpoint Konfigürasyonu
`src/config.py` içinde `PALMATE_CONFIG` ayarlarını güncelleyin.

## 🤝 Katkıda Bulunma

1. **Fork** edin
2. **Feature branch** oluşturun: `git checkout -b feature/amazing-feature`
3. **Değişikliklerinizi commit** edin: `git commit -m 'Add amazing feature'`
4. **Branch'i push** edin: `git push origin feature/amazing-feature`
5. **Pull Request** açın

## ⚡ Performans İpuçları

- **Memory Usage**: Büyük konuşmalar için `max_turns` sınırını ayarlayın
- **API Costs**: Gemini API kullanımını `AI_CONFIG` ile optimize edin  
- **Connection Speed**: `WEBSOCKET_CONFIG` timeout değerlerini ağınıza göre ayarlayın
- **Log Management**: Detaylı loglar için `logging` seviyesini artırın

## 📄 Lisans

Bu proje MIT lisansı altında lisanslanmıştır. Detaylar için `LICENSE` dosyasına bakın.

## 🙋‍♂️ Destek

Sorularınız veya sorunlarınız için:
- **Issues** açın
- **Dokumentasyonu** inceleyin
- **Kod örneklerini** kontrol edin

---

**Made with ❤️ for chatbot testing and AI conversation analysis**
5. Pull Request açın

## 📄 Lisans

MIT License - Ayrıntılar için `LICENSE` dosyasını inceleyin.

## 🆘 Destek

Sorularınız için:
- Issue açın: [GitHub Issues](https://github.com/your-repo/issues)
- Dokümantasyon: Bu README dosyası
- Log dosyaları: `chatbot_simulation.log`

---
**Made with ❤️ for chatbot testing automation**
