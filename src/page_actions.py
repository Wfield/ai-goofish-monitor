"""
闲鱼页面模拟用户行为操作模块。

将所有 Playwright 页面交互操作集中管理，包括：
- 反检测脚本注入
- 首页模拟浏览
- 搜索导航
- 验证弹窗检测
- 筛选条件应用（新发布、个人闲置、包邮、区域、价格）
- 页面截图存档
- 选择器健康检查
"""

import os
from datetime import datetime
from typing import Optional
from urllib.parse import urlencode

from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError

from src.selectors import (
    AD_CLOSE_BUTTON,
    ANTI_DETECT_INIT_SCRIPT,
    BASE_URL,
    CAPTCHA_BAXIA_DIALOG,
    CAPTCHA_MIDDLEWARE_WIDGET,
    FILTER_FREE_SHIPPING,
    FILTER_NEW_PUBLISH,
    FILTER_PERSONAL_ONLY,
    FILTER_REGION_TRIGGER,
    NEW_PUBLISH_VALID_OPTIONS,
    PRICE_INPUT_CONTAINER,
    PRICE_INPUT_PLACEHOLDER,
    REGION_AREA_ITEM_SELECTOR,
    REGION_AREA_WRAP_SELECTOR,
    REGION_FALLBACK_TEXT_RELOCATE,
    REGION_FALLBACK_TEXT_VIEW,
    REGION_POPOVER_CONTAINER,
    REGION_SEARCH_BUTTON,
    SEARCH_URL_TEMPLATE,
)
from src.utils import log_time, random_sleep

SCREENSHOT_DIR = os.path.join("screenshots")


class RiskControlError(Exception):
    """风控/反爬验证触发异常"""


class LoginRequiredError(Exception):
    """登录失效异常"""


def _is_login_url(url: str) -> bool:
    return "login" in url and "passport" in url


def _ensure_screenshot_dir() -> str:
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    return SCREENSHOT_DIR


async def save_screenshot(page: Page, name: str, keyword: str = "") -> Optional[str]:
    """页面截图存档，保存到 screenshots/ 目录，返回截图文件路径。"""
    try:
        _ensure_screenshot_dir()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_keyword = keyword.replace(" ", "_").replace("/", "_")[:30] if keyword else "unknown"
        filename = f"{timestamp}_{safe_keyword}_{name}.png"
        filepath = os.path.join(SCREENSHOT_DIR, filename)
        await page.screenshot(path=filepath, full_page=False)
        print(f"LOG: 截图已保存 → {filepath}")
        return filepath
    except Exception as screenshot_error:
        print(f"LOG: 截图保存失败: {screenshot_error}")
        return None


async def check_selectors_health(page: Page) -> dict[str, bool]:
    """
    选择器健康检查：验证搜索结果页的关键筛选元素是否存在。
    返回各选择器的可用状态字典。
    不可用的选择器会在日志中输出醒目警告，方便在运行日志面板中快速定位。
    """
    results = {}
    checks = {
        "新发布按钮": FILTER_NEW_PUBLISH,
        "个人闲置按钮": FILTER_PERSONAL_ONLY,
        "包邮按钮": FILTER_FREE_SHIPPING,
        "价格输入框": PRICE_INPUT_CONTAINER,
        "广告关闭按钮": AD_CLOSE_BUTTON,
    }
    for label, selector in checks.items():
        try:
            count = await page.locator(selector).count()
            results[label] = count > 0
        except Exception:
            results[label] = False

    # 文本类选择器单独处理
    try:
        region_count = await page.get_by_text(FILTER_REGION_TRIGGER, exact=True).count()
        results["区域筛选"] = region_count > 0
    except Exception:
        results["区域筛选"] = False

    healthy_count = sum(1 for available in results.values() if available)
    total_count = len(results)
    failed_items = [label for label, available in results.items() if not available]

    log_time(f"[选择器健康检查] {healthy_count}/{total_count} 可用")
    for label, available in results.items():
        status = "✅" if available else "❌"
        log_time(f"  {status} {label}")

    if failed_items:
        log_time("==================== 选择器异常警告 ====================")
        log_time(f"以下 {len(failed_items)} 个选择器未找到，对应筛选功能可能失效：")
        for item in failed_items:
            log_time(f"  ⚠️  {item}")
        log_time("可能原因：闲鱼页面改版导致元素变更，请检查 src/selectors.py 中的定义。")
        log_time("========================================================")

    return results


async def inject_anti_detect_script(context) -> None:
    """向浏览器上下文注入反检测脚本。"""
    await context.add_init_script(ANTI_DETECT_INIT_SCRIPT)


async def simulate_homepage_visit(page: Page) -> None:
    """模拟真实用户先访问首页再进行搜索的行为。"""
    log_time("步骤 0 - 模拟真实用户访问首页...")
    await page.goto(BASE_URL, wait_until="domcontentloaded", timeout=30000)
    log_time("[反爬] 在首页停留，模拟浏览...")
    await random_sleep(1, 2)
    await page.evaluate("window.scrollBy(0, Math.random() * 500 + 200)")
    await random_sleep(1, 2)


async def navigate_to_search(page: Page, keyword: str, response_matcher) -> tuple:
    """
    导航到搜索结果页并等待初始搜索 API 响应。

    返回 (initial_response, search_url)。
    """
    log_time("步骤 1 - 导航到搜索结果页...")
    params = {"q": keyword}
    search_url = SEARCH_URL_TEMPLATE.format(query_string=urlencode(params))
    log_time(f"目标URL: {search_url}")

    async with page.expect_response(response_matcher, timeout=30000) as initial_response_info:
        await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)

    if _is_login_url(page.url):
        raise LoginRequiredError(
            f"Login required: redirected to {page.url} (cookies/state likely expired)"
        )

    initial_response = await initial_response_info.value

    try:
        await page.wait_for_selector(FILTER_NEW_PUBLISH, timeout=15000)
    except PlaywrightTimeoutError as wait_error:
        if _is_login_url(page.url):
            raise LoginRequiredError(
                f"Login required: redirected to {page.url} (cookies/state likely expired)"
            ) from wait_error
        raise

    log_time("[反爬] 模拟用户查看页面...")
    await random_sleep(1, 3)

    return initial_response, search_url


async def check_risk_control_dialogs(page: Page, keyword: str) -> None:
    """检测反爬验证弹窗（baxia-dialog / J_MIDDLEWARE_FRAME_WIDGET），如存在则截图并抛出异常。"""
    captcha_checks = [
        (CAPTCHA_BAXIA_DIALOG, "baxia-dialog"),
        (CAPTCHA_MIDDLEWARE_WIDGET, "J_MIDDLEWARE_FRAME_WIDGET"),
    ]
    for selector, dialog_name in captcha_checks:
        dialog = page.locator(selector)
        try:
            await dialog.wait_for(state="visible", timeout=2000)
            print(f"\n==================== CRITICAL BLOCK DETECTED ====================")
            print(f"检测到闲鱼反爬虫验证弹窗 ({dialog_name})，无法继续操作。")
            print("建议：")
            print("1. 停止脚本一段时间再试。")
            print("2. (推荐) 更新登录状态文件或在 .env 中设置 RUN_HEADLESS=false。")
            print(f"任务 '{keyword}' 将在此处中止。")
            print("===================================================================")
            await save_screenshot(page, f"captcha_{dialog_name}", keyword)
            raise RiskControlError(dialog_name)
        except PlaywrightTimeoutError:
            pass


async def close_ad_popup(page: Page) -> None:
    """尝试关闭广告弹窗。"""
    try:
        await page.click(AD_CLOSE_BUTTON, timeout=3000)
        print("LOG: 已关闭广告弹窗。")
    except PlaywrightTimeoutError:
        print("LOG: 未检测到广告弹窗。")


# 旧配置值 → 新页面选项的兼容映射（闲鱼改版后选项文案变更）
_NEW_PUBLISH_LEGACY_MAP: dict[str, str] = {
    "最新发布": "最新",
    "1天以内": "1天内",
    "3天以内": "3天内",
    "7天以内": "7天内",
    "14天以内": "14天内",
}


def _normalize_new_publish_option(raw_option: str) -> str:
    """将用户配置的新发布选项规范化为当前页面支持的文本。"""
    normalized = raw_option.strip()
    if normalized in NEW_PUBLISH_VALID_OPTIONS:
        return normalized
    mapped = _NEW_PUBLISH_LEGACY_MAP.get(normalized)
    if mapped:
        print(f"LOG: 新发布选项 '{normalized}' 已自动映射为 '{mapped}'（闲鱼改版兼容）。")
        return mapped
    print(
        f"LOG: 警告 - 新发布选项 '{normalized}' 不在已知合法值 {NEW_PUBLISH_VALID_OPTIONS} 中，"
        f"将尝试直接使用，可能失败。"
    )
    return normalized


async def apply_new_publish_filter(
    page: Page, option_text: str, response_matcher
) -> Optional[object]:
    """应用"新发布"时间筛选，返回筛选后的 API 响应（失败返回 None）。"""
    resolved_option = _normalize_new_publish_option(option_text)
    try:
        await page.click(FILTER_NEW_PUBLISH)
        await random_sleep(1, 2)
        async with page.expect_response(response_matcher, timeout=20000) as response_info:
            await page.click(f"text={resolved_option}")
            await random_sleep(2, 4)
        return await response_info.value
    except PlaywrightTimeoutError:
        log_time(f"新发布筛选 '{resolved_option}' 请求超时，继续执行。")
        return None
    except Exception as filter_error:
        print(f"LOG: 应用新发布筛选失败: {filter_error}")
        return None


async def apply_personal_only_filter(page: Page, response_matcher) -> Optional[object]:
    """应用"个人闲置"筛选。"""
    async with page.expect_response(response_matcher, timeout=20000) as response_info:
        await page.click(FILTER_PERSONAL_ONLY)
        await random_sleep(2, 4)
    return await response_info.value


async def apply_free_shipping_filter(page: Page, response_matcher) -> Optional[object]:
    """应用"包邮"筛选。"""
    try:
        async with page.expect_response(response_matcher, timeout=20000) as response_info:
            await page.click(FILTER_FREE_SHIPPING)
            await random_sleep(2, 4)
        return await response_info.value
    except PlaywrightTimeoutError:
        log_time("包邮筛选请求超时，继续执行。")
        return None
    except Exception as filter_error:
        print(f"LOG: 应用包邮筛选失败: {filter_error}")
        return None


async def _click_region_column_item(column_locator, text_value: str, desc: str) -> None:
    """在区域弹窗的某一列中点击指定项。"""
    option = column_locator.locator(REGION_AREA_ITEM_SELECTOR, has_text=text_value).first
    if await option.count():
        await option.click()
        await random_sleep(1.5, 2)
        try:
            await option.wait_for(state="attached", timeout=1500)
            await option.wait_for(state="visible", timeout=1500)
        except PlaywrightTimeoutError:
            pass
    else:
        print(f"LOG: 未找到{desc} '{text_value}'，跳过。")


async def apply_region_filter(
    page: Page, region_filter: str, response_matcher
) -> Optional[object]:
    """
    应用区域筛选。region_filter 格式为 "省/市/区"。
    返回筛选后的 API 响应（失败返回 None）。
    """
    try:
        area_trigger = page.get_by_text(FILTER_REGION_TRIGGER, exact=True)
        if not await area_trigger.count():
            print("LOG: 未找到区域筛选触发器。")
            return None

        await area_trigger.first.click()
        await random_sleep(1.5, 2)

        popover_candidates = page.locator(REGION_POPOVER_CONTAINER)
        popover = popover_candidates.filter(
            has=page.locator(REGION_AREA_WRAP_SELECTOR)
        ).last
        if not await popover.count():
            popover = popover_candidates.filter(
                has=page.get_by_text(REGION_FALLBACK_TEXT_RELOCATE)
            ).last
        if not await popover.count():
            popover = popover_candidates.filter(
                has=page.get_by_text(REGION_FALLBACK_TEXT_VIEW)
            ).last
        if not await popover.count():
            print("LOG: 未找到区域弹窗，跳过区域筛选。")
            return None

        await popover.wait_for(state="visible", timeout=5000)

        area_wrap = popover.locator(REGION_AREA_WRAP_SELECTOR).first
        await area_wrap.wait_for(state="visible", timeout=3000)
        columns = area_wrap.locator(":scope > div")
        col_prov = columns.nth(0)
        col_city = columns.nth(1)
        col_dist = columns.nth(2)

        region_parts = [p.strip() for p in region_filter.split("/") if p.strip()]

        if len(region_parts) >= 1:
            await _click_region_column_item(col_prov, region_parts[0], "省份")
            await random_sleep(1, 2)
        if len(region_parts) >= 2:
            await _click_region_column_item(col_city, region_parts[1], "城市")
            await random_sleep(1, 2)
        if len(region_parts) >= 3:
            await _click_region_column_item(col_dist, region_parts[2], "区/县")
            await random_sleep(1, 2)

        search_btn = popover.locator(REGION_SEARCH_BUTTON).first
        if await search_btn.count():
            try:
                async with page.expect_response(
                    response_matcher, timeout=20000
                ) as response_info:
                    await search_btn.click()
                    await random_sleep(2, 3)
                return await response_info.value
            except PlaywrightTimeoutError:
                log_time("区域筛选提交超时，继续执行。")
                return None
        else:
            print("LOG: 未找到区域弹窗的[查看XX件宝贝]按钮，跳过提交。")
            return None

    except PlaywrightTimeoutError:
        log_time(f"区域筛选 '{region_filter}' 请求超时，继续执行。")
        return None
    except Exception as filter_error:
        print(f"LOG: 应用区域筛选 '{region_filter}' 失败: {filter_error}")
        return None
    

async def apply_price_filter(
    page: Page, min_price: Optional[str], max_price: Optional[str], response_matcher
) -> Optional[object]:
    """应用价格区间筛选，返回筛选后的 API 响应。"""
    price_container = page.locator(PRICE_INPUT_CONTAINER).first
    if not await price_container.is_visible():
        print("LOG: 警告 - 未找到价格输入容器。")
        return None

    if min_price:
        await price_container.get_by_placeholder(PRICE_INPUT_PLACEHOLDER).first.fill(min_price)
        await random_sleep(1, 2.5)
    if max_price:
        await price_container.get_by_placeholder(PRICE_INPUT_PLACEHOLDER).nth(1).fill(max_price)
        await random_sleep(1, 2.5)

    async with page.expect_response(response_matcher, timeout=20000) as response_info:
        await page.keyboard.press("Tab")
        await random_sleep(2, 4)
    return await response_info.value


async def apply_all_filters(
    page: Page,
    *,
    keyword: str,
    new_publish_option: str,
    personal_only: bool,
    free_shipping: bool,
    region_filter: str,
    min_price: Optional[str],
    max_price: Optional[str],
    response_matcher,
) -> Optional[object]:
    """
    依次应用所有筛选条件，返回最后一个成功的 API 响应。
    在应用前先做选择器健康检查和截图存档。
    """
    log_time("步骤 2 - 应用筛选条件...")

    # 打印本次任务实际使用的筛选参数
    active_filters = []
    if new_publish_option:
        active_filters.append(f"新发布: {new_publish_option}")
    if personal_only:
        active_filters.append("个人闲置: 是")
    if free_shipping:
        active_filters.append("包邮: 是")
    if region_filter:
        active_filters.append(f"区域: {region_filter}")
    if min_price or max_price:
        price_range = f"{min_price or '不限'} ~ {max_price or '不限'}"
        active_filters.append(f"价格: {price_range}")

    if active_filters:
        log_time(f"[筛选条件] 关键词: {keyword}")
        for filter_desc in active_filters:
            log_time(f"  → {filter_desc}")
    else:
        log_time(f"[筛选条件] 关键词: {keyword}（无额外筛选）")

    # 选择器健康检查
    await check_selectors_health(page)

    final_response = None

    if new_publish_option:
        response = await apply_new_publish_filter(page, new_publish_option, response_matcher)
        if response:
            final_response = response

    if personal_only:
        response = await apply_personal_only_filter(page, response_matcher)
        if response:
            final_response = response

    if free_shipping:
        response = await apply_free_shipping_filter(page, response_matcher)
        if response:
            final_response = response

    if region_filter:
        response = await apply_region_filter(page, region_filter, response_matcher)
        if response:
            final_response = response

    if min_price or max_price:
        response = await apply_price_filter(page, min_price, max_price, response_matcher)
        if response:
            final_response = response

    log_time("所有筛选已完成，开始处理商品列表...")
    return final_response