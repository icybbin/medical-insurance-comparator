import os
import io
import json
import hashlib
import urllib.request
import streamlit as st
from pypdf import PdfReader
from openai import OpenAI

# 1. Basic Page Configuration (Responsive for Mobile & Desktop)

st.set_page_config(
    page_title="香港醫療險PDF對比助手",
    page_icon="🏥",
    layout="centered",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 850px;
    }
    table {
        width: 100%;
        border-collapse: collapse;
        font-size: 14px;
        line-height: 1.5;
    }
    th {
        background-color: rgba(26, 115, 232, 0.15) !important;
        color: inherit !important;
        font-weight: bold;
        text-align: left;
        padding: 12px 10px;
        border-bottom: 2px solid rgba(128, 128, 128, 0.4);
    }
    td {
        padding: 12px 10px;
        border-bottom: 1px solid rgba(128, 128, 128, 0.25);
        vertical-align: top;
        color: inherit !important;
    }
    td:first-child {
        font-weight: bold;
        width: 22%;
        background-color: rgba(128, 128, 128, 0.08) !important;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div style="text-align: center; margin-bottom: 1.2rem;">
    <h1 style="margin-bottom: 0.4rem;">🏥 香港醫療險 PDF 對比</h1>
    <p style="color: gray; font-size: 0.9rem; margin-top: 0;">
        專為理清自願醫保 (VHIS) 與高端醫療條款設計｜支援手機直接選取檔案上傳｜僅作客觀條款整理，絕不提供主觀購買建議
    </p>
</div>
""", unsafe_allow_html=True)

# 2. Load API Key & Speed Mode Settings
default_api_key = ""
try:
    if "OPENROUTER_API_KEY" in st.secrets:
        default_api_key = st.secrets["OPENROUTER_API_KEY"]
except Exception:
    pass

if not default_api_key:
    default_api_key = os.environ.get("OPENROUTER_API_KEY", "")

with st.expander("⚙️ 進階設定（自訂API Key/切換極速商業模型）", expanded=not bool(default_api_key)):
    custom_key = st.text_input(
        "自訂 OpenRouter API Key（留空則使用系統預設）：",
        type="password",
        placeholder="sk-or-v1-..."
    )
    use_fast_paid = st.checkbox(
        "⚡ 啟用商業極速模式（需帳號內有餘額，3–5秒秒出結果，每次約HK\$0.01）",
        value=False
    )

active_api_key = custom_key.strip() if custom_key.strip() else default_api_key

# 3. Mobile-Friendly Dual File Upload Area
st.markdown("### 📄 第一步：上傳兩份醫療險 PDF 文件")
st.info("💡 **手機操作提示**：點擊下方按鈕後，選擇「檔案 / 瀏覽」即可直接從手機或iCloud/Google Drive選取保單小冊子或建議書PDF。")

col1, col2 = st.columns(2)
with col1:
    file_a = st.file_uploader("上傳【計劃 A】PDF", type=["pdf"], key="pdf_a")
with col2:
    file_b = st.file_uploader("上傳【計劃 B】PDF", type=["pdf"], key="pdf_b")


# 4. Core Functions (Cached Parsing + Pinned Golden Model)
@st.cache_data(show_spinner=False)
def extract_key_pages_cached(file_bytes, max_chars=8500):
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
def get_ordered_free_models():
    """置頂實測效果最佳的 particle-1:free，並動態補充線上其他可用免費模型作為備援"""
    primary_models = ["particle-ai/particle-1:free"]
    try:
        url = "https://openrouter." + "ai/api/v1/models"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            exclude = ["flint", "recursive", "r1", "thinking", "reasoning", "qwq"]
            for item in data.get("data", []):
                mid = item.get("id", "")
                low = mid.lower()
                if mid.endswith(":free") and mid not in primary_models and not any(k in low for k in exclude):
                    primary_models.append(mid)
            return primary_models[:5]
    except Exception:
        return primary_models


if "report_cache" not in st.session_state:
    st.session_state.report_cache = {}


def render_export_tools(markdown_text):
    """提供下載與一鍵複製區塊"""
    st.markdown("---")
    col_dl, col_cp = st.columns(2)
    with col_dl:
        import markdown
        html_body = markdown.markdown(markdown_text, extensions=['tables'])
        full_html_report = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>香港醫療險客觀對比報告</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; line-height: 1.6; color: #222; max-width: 850px; margin: 20px auto; padding: 0 16px; }}
  h3 {{ color: #1a365d; border-bottom: 2px solid #1a73e8; padding-bottom: 6px; margin-top: 24px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 14px; }}
  th {{ background-color: #f0f4f8; color: #1a365d; text-align: left; padding: 10px; border: 1px solid #cbd5e1; }}
  td {{ padding: 10px; border: 1px solid #cbd5e1; vertical-align: top; }}
  td:first-child {{ font-weight: bold; background-color: #f8fafc; width: 22%; }}
</style>
</head>
<body>
<h2>🏥 香港醫療險客觀條款對比報告</h2>
{html_body}
</body>
</html>"""

        st.download_button(
            label="📥 下載對比報告 (瀏覽器直接開啟)",
            data=full_html_report.encode("utf-8"),
            file_name="香港醫療險客觀對比報告.html",
            mime="text/html",
            use_container_width=True
        )

    with col_cp:
        with st.expander("📋 點此展開純文字（方便手機全選複製發WhatsApp）"):
            st.code(markdown_text, language="markdown")

# 5. Trigger Analysis & Streaming Output with First-Token Detection

if st.button("🔍 開始生成客觀條款對比表", type="primary", use_container_width=True):
    if not active_api_key:
        st.error("❌ 尚未設定 OpenRouter API Key！請先展開上方的「進階設定」貼上你的API Key，或在雲端Secrets中設定。")
        st.stop()

    if not file_a or not file_b:
        st.warning("⚠️ 請先同時上傳【計劃 A】與【計劃 B】兩份PDF文件再開始對比。")
        st.stop()

    bytes_a = file_a.getvalue()
    bytes_b = file_b.getvalue()
    pair_hash = hashlib.md5(bytes_a + bytes_b).hexdigest()

    if pair_hash in st.session_state.report_cache:
        st.success("⚡ 已從本地快取瞬間載入此兩份保單的對比報告！")
        st.markdown("---")
        cached_md = st.session_state.report_cache[pair_hash]
        st.markdown(cached_md, unsafe_allow_html=True)
        render_export_tools(cached_md)
        st.stop()

    text_a, pages_a = extract_key_pages_cached(bytes_a, max_chars=8500)
    text_b, pages_b = extract_key_pages_cached(bytes_b, max_chars=8500)

    if len(text_a) < 100 or len(text_b) < 100:
        st.error("❌ 無法從PDF中讀取到足夠的文字。這可能是純掃描圖片檔（無文字層），請改用官方電子版PDF產品小冊子或建議書。")
        st.stop()

    prompt = f"""
你是一位專業、客觀且嚴謹的香港醫療保險條款整理專家。請根據下方提供的【計劃 A】與【計劃 B】PDF核心頁面原文，使用**繁體中文**生成一份清晰、結構化的客觀對比報告。

【嚴格遵守規則】：
1. **絕對中立客觀**：只列出事實、數字與條款差異，**嚴禁**給出「推薦買哪一家」、「哪個比較好」等主觀購買建議。
2. **精準標註頁碼**：凡是引用保額、限額、天數或百分比時，請在括號內標註原文出自第幾頁（例如：`每年1,000萬港元 (P.4)`）。
3. **誠實標示缺失**：若提供的頁面中未提及該項目，請直接填寫「未在摘要頁提及/需核對完整條款」，切勿自行猜測編造。
4. 直接輸出乾淨的 Markdown 格式，不要用 ```markdown 代碼區塊包裹。
5. 表格儲存格內請使用分號「；」或頓號分隔多項內容，嚴禁使用 <br> 或任何 HTML 標籤。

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
9. **訂明診斷成像檢測（MRI/CT/PET）**（註明共同保險Co-insurance比例，如30%自付或100%全賠，及每年上限）
10. **非手術癌症治療**（化療、電療、標靶、免疫治療上限）
11. **入院前 / 出院後門診護理**（包含門診次數、天數限制及中醫/物理治療）
12. **精神科住院治療上限**
13. **未知的已有疾病等候期與賠償比例**（列出第1年、第2年、第3年及第4年起的賠償百分比）
14. **保證續保年齡上限**

---

### 🔍 二、 條款核心差異客觀重點（5 點精簡總結）
用 5 個簡潔的條列重點，客觀指出這兩份計劃在**保障結構、賠償方式（分項設限 vs 全數賠償）、自付比例或特殊限制**上最顯著的5個不同之處（同樣不作任何購買推薦）。

---

【計劃A檔案名稱：{file_a.name}（共 {pages_a} 頁）】：
{text_a}

---

【計劃B檔案名稱：{file_b.name}（共 {pages_b} 頁）】：
{text_b}
"""

    or_url = "https://openrouter." + "ai/api/v1"
    client = OpenAI(
        base_url=or_url,
        api_key=active_api_key,
        timeout=45.0,
        max_retries=0,
    )

    if use_fast_paid:
        candidate_models = ["google/gemini-2.5-flash", "openai/gpt-4o-mini"]
    else:
        live_models = []
        # 把實測效果最好的 particle-ai/particle-1:free 放在第一位，其餘作為備援
        candidate_models = ["particle-ai/particle-1:free"]
        for m in live_models:
            if m not in candidate_models:
                candidate_models.append(m)
        if "openrouter/free" not in candidate_models:
            candidate_models.append("openrouter/free")

    status_box = st.empty()
    error_logs = []
    success_flag = False

    for m in candidate_models:
        try:
            status_box.info(f"🧠 正在使用 `{m}` 深度解析保單條款與核對頁碼（約需15–25秒，請稍候）...")
            stream_obj = client.chat.completions.create(
                model=m,
                messages=[
                    {"role": "system", "content": "你是一位嚴謹的香港醫療保險條款整理專家，只輸出客觀繁體中文Markdown對比報告，絕不給出購買建議。"},
                    {"role": "user", "content": prompt}
                ],
                stream=True
            )

            first_piece = ""
            for chunk in stream_obj:
                if chunk.choices and chunk.choices[0].delta.content:
                    first_piece = chunk.choices[0].delta.content
                    break

            if not first_piece:
                error_logs.append(f"{m}: 模型連線成功但未輸出正文（空回應）")
                continue

            status_box.success(f"🚀 已連線 `{m}`，正在即時輸出14項條款對比表...")
            st.markdown("---")

            def stream_generator():
                yield first_piece
                for chunk in stream_obj:
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content

            stream_placeholder = st.empty()
            final_text = ""
            for piece in stream_generator():
                final_text += piece
                stream_placeholder.markdown(final_text, unsafe_allow_html=True)

            clean_final = final_text.replace("```markdown", "").replace("```", "").strip()
            st.session_state.report_cache[pair_hash] = clean_final
            status_box.success(f"✅ 對比報告生成完成！（由 `{m}` 生成，已自動快取）")

            render_export_tools(clean_final)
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
