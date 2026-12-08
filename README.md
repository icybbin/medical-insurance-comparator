# 🏥 HK Medical Insurance PDF Comparator | 香港醫療險PDF對比助手

> **[English](#english-version) | [繁中](#繁中版本)**

🔗 **Live Web App / 線上網頁版體驗**：（[https://hk-medical-compare.streamlit.app/])

---

<a id="english-version"></a>
## English Version

### 💡 Motivation & Background

> *"Built with AI assistance to standardize repetitive policy comparisons into a clean, structured workflow."*

During my previous experience working at an insurance company, I noticed that many colleagues frequently uploaded product brochures (PDFs) from different insurers into general AI chatbots to compare plans. However, every time they did this, they had to rewrite prompts from scratch, the output format was inconsistent, and key medical policy nuances (such as surgical schedules, room level adjustments, or MRI/CT co-insurance) were often missed or buried in long paragraphs.

To solve this, I built a mobile-friendly web tool that standardizes the entire comparison process: simply upload two medical insurance PDFs on your phone or computer, and it automatically extracts a **14-point objective comparison table** with exact page citations—strictly summarizing policy facts without giving subjective purchasing advice.

### ✨ Key Features

* **Mobile-First Responsive Web UI**: Built with **Streamlit**, allowing users to open the link directly on iPhone/Android browsers, upload PDFs straight from mobile files/iCloud/Google Drive, and add it to the home screen like a native app.
* **Smart Key-Page Extraction (`pypdf`)**: Automatically scans uploaded PDFs and prioritizes core benefit schedule pages based on domain keywords to focus on the most relevant figures.
* **14-Point Standardized HK Medical Comparison**: Extracts and compares Geographical Cover, Room Level, Deductibles, Annual/Lifetime Limits, Surgical Fees, MRI/CT Co-insurance, Non-surgical Cancer Treatment, Pre/Post-Hospitalization Outpatient Care, Psychiatric Cover, Unknown Pre-existing Conditions, and Guaranteed Renewal Age.
* **Anti-Hallucination Page Citations**: Every extracted figure or clause includes exact PDF page references `(P.x)` for quick verification against the original brochure.
* **Streaming Output, HTML Export & WhatsApp Copy**: Supports real-time typewriter streaming (`st.write_stream`), MD5 hash caching for instant repeat lookups, **one-click downloadable `.html` reports** (viewable directly in any mobile/desktop browser without extra apps), and a quick-copy panel for sharing via WhatsApp.

### ⚠️ Limitations & Notes

* **Reliance on Free AI Endpoints**: By default, this app routes requests through **OpenRouter's free-tier models** (`:free`). During peak hours, free endpoints can experience queue delays, slower generation speeds (typically 30–60 seconds), or occasional rate limits.
* **Faster Alternative**: If you need instant, commercial-grade speed (3–5 seconds), you can expand the **Advanced Settings** panel in the app, input your own OpenRouter API key with credits, and enable the high-speed paid model option.
* **Text-Based PDFs Only**: Works with official digital PDF brochures/proposals containing selectable text; scanned image-only PDFs are not supported without OCR.

### 🛠️ Tech Stack

* **Frontend & Web Framework**: `Streamlit` (Custom Dark/Light theme responsive CSS)
* **PDF Parsing, Formatting & Caching**: `pypdf`, `markdown` (HTML report rendering), `hashlib` (MD5 session caching)
* **AI Engine**: `openai` SDK connected to **OpenRouter API** (Streaming mode + custom API key override)
* **Cloud Hosting**: **Streamlit Community Cloud**

### ⚙️ Self-Hosting & Setup

1. **Fork** this repository to your GitHub account.
2. Deploy it for free on [Streamlit Community Cloud](https://streamlit.io) pointing to `app.py`.
3. Add your API key in **App Settings -> Secrets**:
   ```toml
   OPENROUTER_API_KEY = "sk-or-v1-your-api-key"
   ```

---

<a id="繁體中文版本"></a>
## 繁中版本

### 💡 創作初衷與背景

> *「結合 AI 協作打造而成的輕量化網頁工具，將繁瑣重複的保單條款對比標準化。」*

之前在保險公司工作時，我發現許多同事為了方便對比其他保司的產品，經常會直接把各家產品小冊子（PDF）丟進通用 AI 聊天機器人裡進行對比。但這樣做有兩個明顯痛點：**每次都要重新構思和輸入提示詞（Prompt），而且 AI 每次輸出的格式不統一，醫療險最關鍵的「魔鬼細節」（如手術分級限額、越級住院扣減、MRI/CT 共同保險比例等）也常常體現不出來。**

因此，我決定開發這個支援手機直接操作的網頁工具，把醫療險的核心審核維度固化下來：只需上傳兩份保單PDF，系統便會自動整理出一份**涵蓋14項核心維度的繁中對比表**並標註原文頁碼，純粹呈現條款事實差異，絕不提供任何主觀購買建議。

### ✨ 核心功能

* **手機友善響應式介面**：基於 **Streamlit** 構建，手機瀏覽器打開連結即可直接從手機檔案庫、iCloud 或Google Drive選取PDF上傳，亦可加入手機主畫面當作快捷App使用。
* **核心保障頁面智能篩選 (`pypdf`)**：自動掃描整份 PDF 並依據醫療險關鍵字優先提取「保障利益表」核心頁面，減少無關法律聲明干擾。
* **香港醫療險 14 大核心維度對比**：自動彙整保障地區、病房級別、墊底費選項、每年/終身限額、外科手術賠償、MRI/CT 共同保險、非手術癌症治療、出入院門診、精神科上限、未知已有疾病賠償階梯及保證續保年齡。
* **原文頁碼標註防幻覺**：所有數據與條款均附上 `(P.x)` 頁碼出處，方便隨時回頭核對原始文件。
* **即時串流、HTML 網頁報告匯出與一鍵轉發**：支援即時顯示生成進度、相同文件組合秒開快取；提供**一鍵下載 `.html` 排版報告**（任何手機或電腦瀏覽器免裝軟件即可直接點開查看表格），並附設純文字展開區方便複製轉發 WhatsApp。


### ⚠️ 現有局限與使用說明

* **免費 AI 節點速度限制**：為實現零成本公開體驗，本工具預設串接 **OpenRouter 免費模型通道（`:free`）**。在網絡高峰時段，免費節點可能需要排隊等候（生成完整對比表約需 30–60 秒），或偶發觸發速率限制。
* **極速模式選項**：若追求 3–5 秒內秒出結果的商業級體驗，可點開網頁上方的「⚙️ 進階設定」，填入已儲值的個人 OpenRouter API Key 並勾選啟用商業極速模式。
* **僅支援文字版 PDF**：適用於官方電子版產品小冊子或建議書；純掃描圖片格式的 PDF 暫無法讀取文字。

### 🛠️ 技術棧 (Tech Stack)

* **網頁介面框架**：`Streamlit`（自適應深色/淺色模式CSS排版）
* **PDF解析、報告渲染與快取**：`pypdf`、`markdown`（HTML表格生成）、`hashlib`（MD5雜湊快取）
* **AI推理介面**：`openai` SDK 串接 **OpenRouter API**（支援串流輸出與自訂Key切換）
* **雲端免費託管**：**Streamlit Community Cloud**

### ⚙️ 部署與環境變數設定

1. **Fork** 本專案至你的 GitHub 帳號。
2. 前往 [Streamlit Community Cloud](https://streamlit.io) 連結你的倉庫並選擇 `app.py` 進行免費部署。
3. 在應用程式後台的 **Settings -> Secrets** 中填入你的 OpenRouter 金鑰：
   ```toml
   OPENROUTER_API_KEY = "sk-or-v1-你的金鑰"
   ```

### 📱 視覺效果

1. 網頁頁面
<img width="857" height="544" alt="image" src="https://github.com/user-attachments/assets/2e8a4dd1-2cd0-402d-8503-02416ef577d0" />

2. 上傳成功頁面
<img width="856" height="586" alt="image" src="https://github.com/user-attachments/assets/ea8e26e8-a92a-4351-83b5-9cccd6158fea" />

3. 產品資訊對比頁面（1）
<img width="867" height="838" alt="image" src="https://github.com/user-attachments/assets/e368ba96-769f-4265-8297-18831ea4b0c3" />

4. 產品資訊對比頁面（2）
<img width="865" height="988" alt="image" src="https://github.com/user-attachments/assets/bbc1d18b-ef76-4e6e-a59f-53832b4f8242" />

5. 用戶下載網頁報告頁面
<img width="853" height="542" alt="image" src="https://github.com/user-attachments/assets/adea3e19-be1b-4173-81cc-7d75b7a9127c" />
