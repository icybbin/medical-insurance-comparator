import os
import json
import hashlib
import urllib.request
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

st.markdown("""
<style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 820px;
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
# 2. 讀取 API Key 與速度模式設定
# ==========================================
default_api_key = ""
try:
    if "OPENROUTER_API_KEY" in st.secrets:
        default_api_key = st.secrets["OPENROUTER_API_KEY"]
except Exception:
    pass

if not default_api_key:
    default_api_key = os.environ.get("OPENROUTER_API_KEY", "")

with st.expander("⚙️ 進階設定（自訂 API Key / 切換極速商業模型）", expanded=not bool(default_api_key)):
    custom_key = st.text_input(
        "自訂 OpenRouter API Key（留空則使用系統預設）：",
        type="password",
        placeholder="sk-or-v1-..."
    )
    use_fast_paid = st.checkbox(
        "⚡ 啟用商業極速模式（需帳號內有餘額，3–5 秒秒出結果，每次約 HK\$0.01）",
        value=False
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

# ==========================================
# 4. 核心功能函數 (快取解析 + 過濾慢速模型)
# ==========================================
@st.cache_data(show_spinner=False)
def extract_key_pages_cached(file_bytes, max_chars=8500):
    import io
    reader = PdfReader(io.BytesIO(file_bytes))
    total_pages = len(reader.pages)
    keywords = [
        "保障表", "保障項目", "每年限額", "終身限額", "病房", "外科醫生",
        "手術", "磁力共振", "電腦掃描", "未知", "已有疾病", "續保",
        "墊底費", "自付費", "Benefit", "Limit", "Deductible"
    ]
    
    priority_pages = []
    other_pages = []
    
    for i in range(total_pages):
        text = reader.pages[i].extract_text() or ""
        text = " ".join(text.split())
        if not text:
            continue
        page_str = f"[第 {i+1} 頁]: {text}"
        score = sum(1 for kw in keywords if kw in text)
        if score >= 2:
            priority_pages.append((score, i, page_str))
        else:
            other_pages.append((i, page_str))
            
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

@st.cache_data(ttl=3600, show_spinner=False)
def get_fast_free_models():
    """向 OpenRouter 查詢線上存活且非慢速推理的主流免費模型"""
    try:
        url = "https://openrouter." + "ai/api/v1/models"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            fast_free = []
            slow_keywords = ["r1", "thinking", "reasoning", "qwq", "flint", "recursive", "deephermes"]
            preferred = ["llama", "mistral", "gemma", "qwen", "gpt", "gemini"]
            for item in data.get("data", []):
                mid = item.get("id", "")
                low = mid.lower()
                if mid.endswith(":free") and not any(k in low for k in slow_keywords):
                    if any(p in low for p in preferred):
                        fast_free.insert(0, mid)
                    else:
                        fast_free.append(mid)
            return fast_free[:6]
    except Exception:
        return []


# 初始化 Session State 用於保存最近一次的對比結果（支援相同檔案 0.1 秒秒開）
if "report_cache" not in st.session_state:
    st.session_state.report_cache = {}

# ==========================================
# 5. 觸發分析與打字機串流輸出
# ==========================================
if st.button("🔍 開始生成客觀條款對比表", type="primary", use_container_width=True):
    if not active_api_key:
        st.error("❌ 尚未設定 OpenRouter API Key！請先展開上方的「進階設定」貼上你的 API Key，或在雲端 Secrets 中設定。")
        st.stop()

    if not file_a or not file_b:
        st.warning("⚠️ 請先同時上傳【計劃 A】與【計劃 B】兩份 PDF 文件再開始對比。")
        st.stop()

    bytes_a = file_a.getvalue()
    bytes_b = file_b.getvalue()
    pair_hash = hashlib.md5(bytes_a + bytes_b).hexdigest()

    # 檢查是否已經比對過這兩份完全相同的 PDF（快取命中則 0.1 秒秒開）
    if pair_hash in st.session_state.report_cache:
        st.success("⚡ 已從本地快取瞬間載入此兩份保單的對比報告！")
        st.markdown("---")
        cached_md = st.session_state.report_cache[pair_hash]
        st.markdown(cached_md)
        st.markdown("---")
        st.download_button(
            label="📥 下載此份對比報告 (.md 文字檔)",
            data=cached_md.encode("utf-8"),
            file_name="香港醫療險客觀對比報告.md",
            mime="text/markdown",
            use_container_width=True
        )
        st.stop()

    text_a, pages_a = extract_key_pages_cached(bytes_a, max_chars=8500)
    text_b, pages_b = extract_key_pages_cached(bytes_b, max_chars=8500)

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

    or_url = "https://openrouter." + "ai/api/v1"
    client = OpenAI(
        base_url=or_url,
        api_key=active_api_key,
        timeout=25.0,  # 單一模型超過 25 秒沒回應就立刻快切下一個
        max_retries=0,
    )

    if use_fast_paid:
        candidate_models = ["google/gemini-2.5-flash", "openai/gpt-4o-mini"]
    else:
        candidate_models = get_fast_free_models()
        if "openrouter/free" not in candidate_models:
            candidate_models.append("openrouter/free")

       status_box = st.empty()
    error_logs = []
    success_flag = False

    for m in candidate_models:
        try:
            status_box.info(f"⚡ 正在嘗試高速節點 `{m}`...")
            stream_obj = client.chat.completions.create(
                model=m,
                messages=[
                    {"role": "system", "content": "你是一位嚴謹的香港醫療保險條款整理專家，只輸出客觀繁體中文Markdown對比報告，絕不給出購買建議。"},
                    {"role": "user", "content": prompt}
                ],
                stream=True
            )

            # 先讀取第一個有效文字片段，確認該模型真的有在輸出正文
            first_piece = ""
            for chunk in stream_obj:
                if chunk.choices and chunk.choices[0].delta.content:
                    first_piece = chunk.choices[0].delta.content
                    break

            if not first_piece:
                error_logs.append(f"{m}: 模型連線成功但未輸出正文（空回應）")
                continue

            status_box.success(f"🚀 已連線 `{m}`，正在即時生成對比表...")
            st.markdown("---")

            def stream_generator():
                yield first_piece
                for chunk in stream_obj:
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content

            final_text = st.write_stream(stream_generator())
            clean_final = final_text.replace("```markdown", "").replace("```", "").strip()
            st.session_state.report_cache[pair_hash] = clean_final
            status_box.success(f"✅ 對比報告生成完成！（由 `{m}` 生成，已自動快取）")
            st.markdown("---")

            st.download_button(
                label="📥 下載此份對比報告 (.md 文字檔)",
                data=clean_final.encode("utf-8"),
                file_name="香港醫療險客觀對比報告.md",
                mime="text/markdown",
                use_container_width=True
            )
            success_flag = True
            break

        except Exception as e:
            detail = getattr(e, "body", str(e))
            error_logs.append(f"{m}: {detail}")

    if not success_flag:
        status_box.empty()
        st.error("❌ 目前免費 AI 節點暫時無有效回應，詳細原因如下（建議可於進階設定勾選商業極速模式或稍後重試）：")
        with st.expander("查看詳細錯誤日誌"):
            for err in error_logs:
                st.code(err)
