"""
闲鱼页面选择器集中管理模块。

所有 Playwright 页面选择器统一在此定义，方便在闲鱼网页改版时快速定位和更新。
选择器按功能区域分组，并标注稳定性等级：
  ⭐⭐⭐⭐ 基于文本内容，极少变动
  ⭐⭐⭐   基于语义属性（placeholder/role），较少变动
  ⭐⭐     基于模糊类名匹配 [class*='...']，中等风险
  ⭐       基于精确哈希类名，改版必挂
"""

# ---------------------------------------------------------------------------
# 反爬验证弹窗
# ---------------------------------------------------------------------------
CAPTCHA_BAXIA_DIALOG = "div.baxia-dialog-mask"
CAPTCHA_MIDDLEWARE_WIDGET = "div.J_MIDDLEWARE_FRAME_WIDGET"

# ---------------------------------------------------------------------------
# 广告弹窗
# ---------------------------------------------------------------------------
AD_CLOSE_BUTTON = "div[class*='closeIconBg']"

# ---------------------------------------------------------------------------
# 搜索结果页 — 筛选按钮（基于文本，⭐⭐⭐⭐）
# ---------------------------------------------------------------------------
FILTER_NEW_PUBLISH = "text=新发布"
FILTER_PERSONAL_ONLY = "text=个人闲置"
FILTER_FREE_SHIPPING = "text=包邮"

# "新发布"下拉菜单的合法选项（闲鱼最新改版）
NEW_PUBLISH_VALID_OPTIONS = {"最新", "1天内", "3天内", "7天内", "14天内"}
FILTER_REGION_TRIGGER = "区域"  # 用于 page.get_by_text(exact=True)

# ---------------------------------------------------------------------------
# 搜索结果页 — 价格输入（⭐⭐⭐）
# ---------------------------------------------------------------------------
PRICE_INPUT_CONTAINER = 'div[class*="search-price-input-container"]'
PRICE_INPUT_PLACEHOLDER = "¥"  # 用于 get_by_placeholder

# ---------------------------------------------------------------------------
# 搜索结果页 — 区域筛选弹窗
# ---------------------------------------------------------------------------
REGION_POPOVER_CONTAINER = "div.ant-popover"
REGION_AREA_WRAP_SELECTOR = ".areaWrap--FaZHsn8E, [class*='areaWrap']"  # ⭐⭐ 含哈希回退
REGION_AREA_ITEM_SELECTOR = ".provItem--QAdOx8nD, [class*='provItem']"  # ⭐⭐ 含哈希回退
REGION_SEARCH_BUTTON = "div.searchBtn--Ic6RKcAb, div[class*='searchBtn']"  # ⭐⭐ 含哈希回退
REGION_FALLBACK_TEXT_RELOCATE = "重新定位"  # 回退文本
REGION_FALLBACK_TEXT_VIEW = "查看"  # 回退文本

# ---------------------------------------------------------------------------
# 搜索结果页 — 翻页（⭐⭐）
# ---------------------------------------------------------------------------
NEXT_PAGE_BUTTON = (
    "button[class*='search-pagination-arrow-container']"
    ":has([class*='search-pagination-arrow-right'])"
    ":not([disabled])"
)

# ---------------------------------------------------------------------------
# 搜索结果 API URL 片段（⭐⭐⭐⭐ 极稳定）
# ---------------------------------------------------------------------------
SEARCH_RESULTS_API_FRAGMENT = "/h5/mtop.taobao.idlemtopsearch.pc.search/1.0/"

# ---------------------------------------------------------------------------
# 用户主页相关 API URL 片段（⭐⭐⭐⭐）
# ---------------------------------------------------------------------------
USER_HEAD_API_FRAGMENT = "mtop.idle.web.user.page.head"
USER_ITEMS_API_FRAGMENT = "mtop.idle.web.xyh.item.list"
USER_RATINGS_API_FRAGMENT = "mtop.idle.web.trade.rate.list"
USER_RATING_TAB_XPATH = "//div[text()='信用及评价']/ancestor::li"

# ---------------------------------------------------------------------------
# 反检测 JS 注入脚本
# ---------------------------------------------------------------------------
ANTI_DETECT_INIT_SCRIPT = """
    // 移除webdriver标识
    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});

    // 模拟真实移动设备的navigator属性
    Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
    Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en-US', 'en']});

    // 添加chrome对象
    window.chrome = {runtime: {}, loadTimes: function() {}, csi: function() {}};

    // 模拟触摸支持
    Object.defineProperty(navigator, 'maxTouchPoints', {get: () => 5});

    // 覆盖permissions查询（避免暴露自动化）
    const originalQuery = window.navigator.permissions.query;
    window.navigator.permissions.query = (parameters) => (
        parameters.name === 'notifications' ?
            Promise.resolve({state: Notification.permission}) :
            originalQuery(parameters)
    );
"""

# ---------------------------------------------------------------------------
# 商品详情页 — 购买按钮（⭐⭐ 含哈希回退）
# ---------------------------------------------------------------------------
BUY_NOW_BUTTON = "div[class*='right--'], div[class*='buttons'] >> text=立即购买"  # 详情页"立即购买"
BUY_NOW_BUTTON_FALLBACK = "text=立即购买"  # 文本回退 ⭐⭐⭐⭐

# ---------------------------------------------------------------------------
# 订单确认页 — 确认购买按钮（⭐⭐ 含哈希回退）
# ---------------------------------------------------------------------------
CONFIRM_BUY_BUTTON = "div[class*='button--']:has-text('确认购买')"  # 订单确认页
CONFIRM_BUY_BUTTON_FALLBACK = "text=确认购买"  # 文本回退 ⭐⭐⭐⭐
ORDER_PAGE_URL_FRAGMENT = "create-order"  # 订单确认页 URL 特征
PAYMENT_PAGE_URL_FRAGMENT = "cashier"  # 支付页 URL 特征（收银台）

# ---------------------------------------------------------------------------
# 网站基础 URL
# ---------------------------------------------------------------------------
BASE_URL = "https://www.goofish.com/"
SEARCH_URL_TEMPLATE = "https://www.goofish.com/search?{query_string}"
USER_PROFILE_URL_TEMPLATE = "https://www.goofish.com/personal?userId={user_id}"