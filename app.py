import streamlit as st
import pandas as pd
from dataclasses import dataclass, field
from typing import List

# ==========================================
# 核心邏輯層 (Core Logic)
# ==========================================

@dataclass
class WageItem:
    """薪資科目定義"""
    name: str
    amount: float
    is_wage: bool = True        # 是否屬於工資
    is_taxable: bool = True

    def to_dict(self):
        return {
            "項目名稱": self.name,
            "金額": int(self.amount),
            "納入工資": "✅" if self.is_wage else "❌",
            "應稅": "✅" if self.is_taxable else "❌"
        }

@dataclass
class EmployeeProfile:
    """員工設定檔"""
    base_salary: float = 0.0
    wage_items: List[WageItem] = field(default_factory=list) 
    
    @property
    def total_wage_amount(self) -> float:
        """月薪資總額"""
        total = self.base_salary
        for item in self.wage_items:
            if item.is_wage:
                total += item.amount
        return total

    @property
    def hourly_wage_rate(self) -> float:
        """平日每小時工資額 (月薪/240)"""
        if self.total_wage_amount == 0: return 0.0
        return round(self.total_wage_amount / 240, 2)

    def calculate_overtime_pay(self, day_type: str, hours: float) -> dict:
        """
        核心算法：根據不同日子計算加班費
        """
        rate = self.hourly_wage_rate
        pay = 0.0
        details = []

        if hours <= 0:
            return {"pay": 0, "details": ["無加班"]}

        # ------------------------------------------------
        # 1. 平日加班 (Work Day)
        # ------------------------------------------------
        if day_type == "平日 (Work Day)":
            if hours <= 2:
                pay = hours * rate * (4/3)
                details.append(f"{hours}小時 x 1.34倍")
            else:
                first_part = 2 * rate * (4/3)
                rest_hours = hours - 2
                second_part = rest_hours * rate * (5/3)
                pay = first_part + second_part
                details.append(f"前2小時 x 1.34倍 = ${int(first_part)}")
                details.append(f"後{rest_hours}小時 x 1.67倍 = ${int(second_part)}")

        # ------------------------------------------------
        # 2. 休息日加班 (Rest Day)
        # ------------------------------------------------
        elif day_type == "休息日 (Rest Day)":
            # 階段1: 前2小時
            h1 = min(hours, 2)
            p1 = h1 * rate * (4/3)
            pay += p1
            if h1 > 0: details.append(f"前{h1}小時 (x1.34) = ${int(p1)}")

            # 階段2: 第3-8小時
            if hours > 2:
                h2 = min(hours - 2, 6)
                p2 = h2 * rate * (5/3)
                pay += p2
                details.append(f"第3-8小時之{h2}小時 (x1.67) = ${int(p2)}")

            # 階段3: 第9小時以後
            if hours > 8:
                h3 = hours - 8
                p3 = h3 * rate * (8/3) 
                pay += p3
                details.append(f"第9小時後之{h3}小時 (x2.67) = ${int(p3)}")

        # ------------------------------------------------
        # 3. 國定假日/特休 (Holiday)
        # ------------------------------------------------
        elif day_type == "國定假日/特休 (Holiday)":
            if hours <= 8:
                pay = 8 * rate 
                details.append(f"8小時內 (加發一日工資) = ${int(pay)}")
            else:
                base_pay = 8 * rate
                rest_hours = hours - 8
                extra_pay = rest_hours * rate * (4/3) 
                pay = base_pay + extra_pay
                details.append(f"8小時內 (加發一日) = ${int(base_pay)}")
                details.append(f"第9小時後{rest_hours}小時 (x1.34) = ${int(extra_pay)}")

        # ------------------------------------------------
        # 4. 例假日 (Regular Leave)
        # ------------------------------------------------
        elif day_type == "例假日 (Regular Leave)":
            details.append("⚠️ 警告：例假日除天災事變外不得加班。")
            pay = 8 * rate # 違法加班通常請求加倍工資
        
        return {"pay": int(pay), "details": details}

# ==========================================
# 介面層 (UI Layer)
# ==========================================

st.set_page_config(page_title="勞資沙盒 - 加班費計算機", layout="wide")
st.title("⚖️ 勞資工作室 - 智能加班費引擎")

# --- 左側：薪資結構 ---
st.sidebar.header("1. 建立薪資檔案")
base_salary = st.sidebar.number_input("本薪 / 底薪", value=30000, step=1000)

st.sidebar.subheader("新增津貼")
with st.sidebar.form("add_item"):
    c1, c2 = st.columns(2)
    new_name = c1.text_input("名稱", "職務津貼")
    new_amount = c2.number_input("金額", 2000)
    is_wage = st.checkbox("納入工資 (影響時薪)", True)
    
    submitted = st.form_submit_button("加入")
    if submitted:
        # 【關鍵修正】改名為 saved_allowances，避開舊變數名稱
        if "saved_allowances" not in st.session_state:
            st.session_state.saved_allowances = []
        
        # 強制轉型檢查 (雙重保險)
        if not isinstance(st.session_state.saved_allowances, list):
            st.session_state.saved_allowances = []
            
        st.session_state.saved_allowances.append({
            "name": new_name, 
            "amount": new_amount, 
            "is_wage": is_wage
        })

# 重置按鈕
if st.sidebar.button("重置"):
    st.session_state.saved_allowances = []

# 建立物件 (從新的 saved_allowances 讀取資料)
items = [WageItem(i['name'], i['amount'], i['is_wage']) for i in st.session_state.get('saved_allowances', [])]
profile = EmployeeProfile(base_salary, items)

# --- 右側：計算結果 ---
col1, col2 = st.columns([1, 2])

with col1:
    st.subheader("📋 薪資結構")
    # 顯示表格
    display_df = pd.DataFrame([{"本薪": int(base_salary)}] + [i.to_dict() for i in items])
    if not display_df.empty:
        st.dataframe(display_df.T, use_container_width=True)
    
    st.markdown(f"### 時薪: **${profile.hourly_wage_rate}**")
    st.caption(f"月薪總額: ${int(profile.total_wage_amount):,}")

with col2:
    st.subheader("🧮 萬用加班費試算")
    
    # 互動輸入區
    c_day, c_hour = st.columns(2)
    day_type = c_day.selectbox("今天是什麼日子？", 
        ["平日 (Work Day)", "休息日 (Rest Day)", "國定假日/特休 (Holiday)", "例假日 (Regular Leave)"])
    work_hours = c_hour.slider("加班時數 / 出勤時數", 0.0, 12.0, 2.0, 0.5)

    # 即時運算
    result = profile.calculate_overtime_pay(day_type, work_hours)
    
    # 顯示結果卡片
    st.divider()
    if day_type == "例假日 (Regular Leave)":
        st.error(f"應付加班費：${result['pay']}")
    else:
        st.success(f"應付加班費：${result['pay']}")
    
    st.write("計算公式明細：")
    for detail in result['details']:
        st.code(detail)