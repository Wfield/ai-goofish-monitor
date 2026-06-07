"""
闲鱼商品购买流程操作模块。

在商品详情页执行购买流程：
1. 点击"立即购买"按钮
2. 在订单确认页点击"确认购买"按钮
3. 等待支付页面加载完成后关闭页面

每一步都有详细日志，出错也会记录日志和截图。
"""

from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError

from src.page_actions import save_screenshot
from src.selectors import (
    BUY_NOW_BUTTON,
    BUY_NOW_BUTTON_FALLBACK,
    CONFIRM_BUY_BUTTON,
    CONFIRM_BUY_BUTTON_FALLBACK,
    ORDER_PAGE_URL_FRAGMENT,
    PAYMENT_PAGE_URL_FRAGMENT,
)
from src.utils import log_time, random_sleep

from datetime import datetime
from typing import Optional


async def _click_with_fallback(page: Page, primary_selector: str, fallback_selector: str, label: str) -> bool:
    """尝试点击主选择器，失败则用回退选择器，返回是否成功。"""
    for selector in (primary_selector, fallback_selector):
        try:
            locator = page.locator(selector).first
            if await locator.count() > 0 and await locator.is_visible():
                await locator.click(timeout=10000)
                log_time(f"[购买流程] ✅ 已点击: {label} (选择器: {selector})")
                return True
        except Exception:
            continue
    return False


async def execute_purchase_flow(detail_page: Page, keyword: str = "", item_title: str = "") -> Optional[str]:
    """
    在商品详情页执行购买流程。

    流程：
      1. 点击"立即购买"按钮
      2. 等待订单确认页加载
      3. 点击"确认购买"按钮
      4. 等待支付页面加载完成

    Args:
        detail_page: 已打开商品详情页的 Playwright Page 对象
        keyword: 搜索关键词（用于截图命名）
        item_title: 商品标题（用于日志）

    Returns:
        锁单成功时返回 ISO 格式时间字符串，失败返回 None。
    """
    short_title = (item_title[:30] + "...") if len(item_title) > 30 else item_title
    log_time(f"[购买流程] 开始 — 商品: {short_title}")

    # ===== 步骤 1: 点击"立即购买"按钮 =====
    log_time("[购买流程] 步骤 1/3 — 查找并点击「立即购买」按钮...")
    await random_sleep(0.5, 1)

    clicked = await _click_with_fallback(
        detail_page, BUY_NOW_BUTTON, BUY_NOW_BUTTON_FALLBACK, "立即购买"
    )
    if not clicked:
        log_time("[购买流程] ❌ 未找到「立即购买」按钮，购买流程终止。")
        await save_screenshot(detail_page, "buy_btn_not_found", keyword)
        return None

    # ===== 步骤 2: 等待订单确认页加载 =====
    log_time("[购买流程] 步骤 2/3 — 等待订单确认页加载...")
    try:
        await detail_page.wait_for_url(
            f"**/{ORDER_PAGE_URL_FRAGMENT}**", timeout=15000
        )
        log_time("[购买流程] ✅ 订单确认页已加载。")
    except PlaywrightTimeoutError:
        log_time("[购买流程] ❌ 等待订单确认页超时，可能未跳转或被拦截。")
        await save_screenshot(detail_page, "order_page_timeout", keyword)
        return None
    except Exception as navigation_error:
        log_time(f"[购买流程] ❌ 跳转订单确认页异常: {navigation_error}")
        await save_screenshot(detail_page, "order_page_error", keyword)
        return None

    await random_sleep(0.5, 1)

    # 点击"确认购买"按钮
    log_time("[购买流程] 步骤 2/3 — 查找并点击「确认购买」按钮...")
    clicked = await _click_with_fallback(
        detail_page, CONFIRM_BUY_BUTTON, CONFIRM_BUY_BUTTON_FALLBACK, "确认购买"
    )
    if not clicked:
        log_time("[购买流程] ❌ 未找到「确认购买」按钮，购买流程终止。")
        await save_screenshot(detail_page, "confirm_btn_not_found", keyword)
        return None

    # ===== 步骤 3: 等待支付页面加载完成 =====
    log_time("[购买流程] 步骤 3/3 — 等待支付页面加载...")
    locked_at = datetime.now().isoformat()
    try:
        await detail_page.wait_for_url(
            f"**/{PAYMENT_PAGE_URL_FRAGMENT}**", timeout=20000
        )
        log_time("[购买流程] ✅ 支付页面已加载，购买流程完成。")
        await save_screenshot(detail_page, "payment_page_reached", keyword)
        return locked_at
    except PlaywrightTimeoutError:
        current_url = detail_page.url
        log_time(f"[购买流程] ⚠️ 等待支付页超时，当前URL: {current_url}")
        if ORDER_PAGE_URL_FRAGMENT not in current_url:
            log_time("[购买流程] 页面已跳转离开订单页，可能已进入支付流程。")
            await save_screenshot(detail_page, "payment_page_uncertain", keyword)
            return locked_at
        log_time("[购买流程] ❌ 仍停留在订单页，确认购买可能未成功。")
        await save_screenshot(detail_page, "payment_page_timeout", keyword)
        return None
    except Exception as payment_error:
        log_time(f"[购买流程] ❌ 等待支付页异常: {payment_error}")
        await save_screenshot(detail_page, "payment_page_error", keyword)
        return None