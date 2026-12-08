import os
import streamlit as st
from pypdf import PdfReader
from openai import OpenAI

# ==========================================
# 1. 網頁基本設定 (適配手機與電腦螢幕)
# ==========================================
st.set_page_config(
    page_title="香港醫療險 PDF 客觀對比助手",
    page_icon="🏥",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# 自訂 CSS 優化手機閱讀與表格滑動體驗
st.markdown("""
<style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 800px;
    }
    table {
        width: 100%;
        border-collapse: collapse;
        font-size: 14px;
    }
    th {
        background-color: #f0f4f8;
        color: #1a365d;
        font-weight: bold;
        text-align: left;
        padding: 10px 8px;
        border-bottom: 2px solid #cbd5e1;
    }
    td {
        padding: 10px 8px;
        border-bottom: 1px solid #e2e8f0;
        vertical-align: top;
    }
</style>
""", unsafe_allow_html=True)

st.title("🏥 香港醫療險 PDF 客觀對比助手")
st.caption("專為理清自願醫保 (VHIS) 與高端醫療條款設計｜支援手機直接選取檔案上傳｜僅作客觀條款整理，絕不提供主觀購買建議")

# ==========================================
# 2. 讀取 API Key (支援雲端預設與自訂覆蓋)
# ==========================================
default_api_key = ""
try:
    if "OPENROUTER_API_KEY" in st.secrets:
        default_api_key = st.secrets["OPENROUTER_API_KEY"]
except Exception:
    pass

if not default_api_key:
    default_api_key = os.environ.get("OPENROUTER_API_KEY", "")

with st.expander("⚙️ 進階設定（選填：自訂 OpenRouter API Key）", expanded=not bool(default_api_key)):
    custom_key = st.text_input(
        "如預設免費額度繁忙，可在此貼上你自己的 OpenRouter API Key：",
        type="password",
        placeholder="sk-or-v1-..."
    )

active_api_key = custom_key.strip() if custom_key.strip() else default_api_key

# ==========================================
# 3. 手機友善雙檔案上傳區
# ==========================================
st.markdown("### 📄 第一步：上傳兩份醫療險 PDF 文件")
st.info("💡 **手機操作提示**：點擊下方按鈕後，選擇「檔案 / 瀏覽」即可直接從手機或 iCloud/Google Drive 選取保單小冊子或建議書 PDF。")

col1, col2 = st.columns(2)
with col1:
    file_a = st.file_uploader("上傳【計劃 A】PDF", type=["pdf"], key="pdf_a")
with col2:
    file_b = st.file_uploader("上傳【計劃 B】PDF", type=["pdf"], key="pdf_b")

# 提取 PDF 核心保障頁面並附上頁碼標籤 (過濾無關法律條文，大幅節省 Token)
def extract_key_pages_with_pages(uploaded_file, max_chars=9000):
    reader = PdfReader(uploaded_file)
    total_pages = len(reader.pages)
    keywords = ["保障表", "保障項目", "每年限額", "終身限額", "病房", "外科醫生", "手術", "磁力共振", "電腦掃描", "未知", "已有疾病", "續保", "墊底費", "自付費", "Benefit", "Limit"]
    
    priority_pages = []
    other_pages = []
    
    for i in range(total_pages):
        text = reader.pages[i].extract_text() or ""
        text = " ".join(text.split())
        if not text:
            continue
        page_str = f"[第 {i+1} 頁]: {text}"
        # 計算該頁命中多少個核心醫療險關鍵字
        score = sum(1 for kw in keywords if kw in text)
        if score >= 2:
            priority_pages.append((score, i, page_str))
        else:
            other_pages.append((i, page_str))
            
    # 優先選取關鍵字最密集的頁面（通常是保障利益表）
    priority_pages.sort(key=lambda x: (-x[0], x[1]))
    selected = [p[2] for p in priority_pages] + [p[1] for p in other_pages]
    
    result_text = ""
    for p in selected:
        if len(result_text) + len(p) > max_chars:
            remaining = max_chars - len(result_text)
            if remaining > 300:
                result_text += "\n" + p[:remaining]
            break
        result_text += ("\n" + p) if result_text else p
        
    return result_text, total_pages

# ==========================================
# 4. 觸發分析與生成客觀對比表
# ==========================================
if st.button("🔍 開始生成客觀條款對比表", type="primary", use_container_width=True):
    if not active_api_key:
        st.error("❌ 尚未設定 OpenRouter API Key！請先展開上方的「進階設定」貼上你的 API Key，或在雲端 Secrets 中設定。")
        st.stop()

    if not file_a or not file_b:
        st.warning("⚠️ 請先同時上傳【計劃 A】與【計劃 B】兩份 PDF 文件再開始對比。")
        st.stop()

    with st.spinner("📖 正在智能篩選核心保障表並生成對比報告（約 10–20 秒）..."):
        try:
            text_a, pages_a = extract_key_pages_with_pages(file_a, max_chars=9000)
            text_b, pages_b = extract_key_pages_with_pages(file_b, max_chars=9000)

            if len(text_a) < 100 or len(text_b) < 100:
                st.error("❌ 無法從 PDF 中讀取到足夠的文字。這可能是純掃描圖片檔（無文字層），請改用官方電子版 PDF 產品小冊子或建議書。")
                st.stop()

            prompt = f"""
你是一位專業、客觀且嚴謹的香港醫療保險條款整理專家。請根據下方提供的【計劃 A】與【計劃 B】PDF 核心頁面原文，使用**繁體中文**生成一份清晰、結構化的客觀對比報告。

【嚴格遵守規則】：
1. **絕對中立客觀**：只列出事實、數字與條款差異，**嚴禁**給出「推薦買哪一家」、「哪個比較好」等主觀購買建議。
2. **精準標註頁碼**：凡是引用保額、限額、天數或百分比時，請在括號內標註原文出自第幾頁（例如：`每年 1,000 萬港元 (P.4)`）。
3. **誠實標示缺失**：若提供的頁面中未提及該項目，請直接填寫「未在摘要頁提及 / 需核對完整條款」，切勿自行猜測編造。
4. 直接輸出乾淨的 Markdown 格式，不要用 ```markdown 代碼區塊包裹。

請嚴格按照以下兩個部分輸出：

### 📊 一、 核心保障與條款對比表

請建立一張 Markdown 表格，欄位為：`對比項目` | `計劃 A（填入實際產品名稱）` | `計劃 B（填入實際產品名稱）`

必須包含以下 **14 個香港醫療險核心對比項目**（按順序排列）：
1. **保險公司與產品名稱**（註明屬於自願醫保標準/靈活計劃或高端醫療）
2. **保障地區**（如：全球、全球不含美國、亞洲區等，及非指定地區賠償扣減規則）
3. **病房級別**（如：普通房、半私家房、私家房，及越級住院調整規則）
4. **墊底費 / 自付費選項**（Deductible，列出可選金額）
5. **每年保障總限額**
6. **終身保障總限額**（註明是否設終身上限）
7. **病房及膳食費上限**（全數賠償或每日上限金額）
8. **外科醫生費 / 手術費賠償**（全數賠償，或按大/中/小型手術分級設限）
9. **訂明診斷成像檢測（MRI / CT / PET）**（註明共同保險 Co-insurance 比例，如 30% 自付或 100% 全賠，及每年上限）
10. **非手術癌症治療**（化療、電療、標靶、免疫治療上限）
11. **入院前 / 出院後門診護理**（包含門診次數、天數限制及中醫/物理治療）
12. **精神科住院治療上限**
13. **未知的已有疾病等候期與賠償比例**（列出第 1 年、第 2 年、第 3 年及第 4 年起的賠償百分比）
14. **保證續保年齡上限**

---

### 🔍 二、 條款核心差異客觀重點（5 點精簡總結）
用 5 個簡潔的條列重點，客觀指出這兩份計劃在**保障結構、賠償方式（分項設限 vs 全數賠償）、自付比例或特殊限制**上最顯著的 5 個不同之處（同樣不作任何購買推薦）。

---

【計劃 A 檔案名稱：{file_a.name}（共 {pages_a} 頁）】：
{text_a}

---

【計劃 B 檔案名稱：{file_b.name}（共 {pages_b} 頁）】：
{text_b}
"""
            import urllib.request
            import json
            
            def get_live_free_models():
                try:
                    req = urllib.request.Request("https://openrouter.ai/api/v1")
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                        live_free = []
                        for item in data.get("data", []):
                            mid = item.get("id", "")
                            if mid.endswith(":free") and item.get("context_length", 0) >= 16000:
                                live_free.append(mid)
                        return live_free[:5]
                except Exception:
                    return []

            client = OpenAI(
                base_url="https://openrouter.ai",
                api_key=active_api_key,
                timeout=60.0,
                max_retries=0,
                default_headers={
                    "HTTP-Referer": "https://streamlit.app",
                    "X-Title": "HK Medical Insurance Comparator"
                }
            )

            free_models = get_live_free_models()
            if "openrouter/free" not in free_models:
                free_models.insert(0, "openrouter/free")

            result_md = ""
            error_logs = []
            for m in free_models:
                try:
                    response = client.chat.completions.create(
                        model=m,
                        messages=[
                            {"role": "system", "content": "你是一位嚴謹的香港醫療保險條款整理專家，只輸出客觀繁體中文Markdown對比報告，絕不給出購買建議。"},
                            {"role": "user", "content": prompt}
                        ]
                    )
                    content = response.choices[0].message.content
                    if content:
                        result_md = content.replace("```markdown", "").replace("```", "").strip()
                        break
                except Exception as e:
                    error_logs.append(f"{m}: {str(e)}")

            if not result_md:
                st.error("❌ AI 服務請求失敗，詳細原因如下（可檢查 Secrets 金鑰或稍後再試）：")
                with st.expander("查看詳細錯誤日誌"):
                    for err in error_logs:
                        st.code(err)
            else:
                st.success("✅ 對比表生成完成！（手機用戶可左右滑動表格查看完整欄位）")
                st.markdown("---")
                st.markdown(result_md)
                st.markdown("---")

                st.download_button(
                    label="📥 下載此份對比報告 (.md 文字檔)",
                    data=result_md.encode("utf-8"),
                    file_name="香港醫療險客觀對比報告.md",
                    mime="text/markdown",
                    use_container_width=True
                )

        except Exception as e:
            st.error(f"❌ 解析過程中發生錯誤：{e}")
