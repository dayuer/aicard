"""
微信公众号发布客户端

两级能力：
  1. 图片素材上传（临时/永久自适应）
  2. SEO 图文发布（图片 + 优化正文 → 草稿 → 发布）

权限自动探测，认证号走完整图文链路，未认证号降级为纯素材上传。

环境变量（或 .env 文件）：
  WECHAT_APPID   — 公众号 AppID
  WECHAT_SECRET  — 公众号 AppSecret
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import requests

# ── 微信 API 端点 ──
_API_BASE = "https://api.weixin.qq.com/cgi-bin"
_TOKEN_URL = f"{_API_BASE}/token"
_UPLOAD_TEMP_URL = f"{_API_BASE}/media/upload"
_ADD_MATERIAL_URL = f"{_API_BASE}/material/add_material"
_DRAFT_ADD_URL = f"{_API_BASE}/draft/add"
_PUBLISH_URL = f"{_API_BASE}/freepublish/submit"

_ERR_UNAUTHORIZED = 48001


class WeChatError(Exception):
    """微信 API 错误"""

    def __init__(self, errcode: int, errmsg: str):
        self.errcode = errcode
        self.errmsg = errmsg
        super().__init__(f"微信 API 错误 [{errcode}]: {errmsg}")


class WeChatPublisher:
    """微信公众号发布客户端（自适应权限）"""

    def __init__(
        self,
        appid: str | None = None,
        secret: str | None = None,
    ):
        self.appid = appid or os.getenv("WECHAT_APPID", "")
        self.secret = secret or os.getenv("WECHAT_SECRET", "")
        if not self.appid or not self.secret:
            raise ValueError(
                "缺少微信公众号凭证。请在 .env 中配置 WECHAT_APPID 和 WECHAT_SECRET"
            )
        self._token: str = ""
        self._token_expires: float = 0
        self._has_permanent: bool | None = None
        self._has_draft: bool | None = None

    # ═══════════════════════════════════════════════════════════
    # Access Token
    # ═══════════════════════════════════════════════════════════

    def get_access_token(self) -> str:
        """获取 access_token（自动缓存）"""
        if self._token and time.time() < self._token_expires - 300:
            return self._token
        resp = requests.get(_TOKEN_URL, params={
            "grant_type": "client_credential",
            "appid": self.appid,
            "secret": self.secret,
        }, timeout=10)
        data = resp.json()
        if "errcode" in data and data["errcode"] != 0:
            raise WeChatError(data["errcode"], data.get("errmsg", "未知错误"))
        self._token = data["access_token"]
        self._token_expires = time.time() + data.get("expires_in", 7200)
        return self._token

    # ═══════════════════════════════════════════════════════════
    # 图片上传
    # ═══════════════════════════════════════════════════════════

    def upload_temp_image(self, path: Path) -> dict:
        """临时素材上传（所有账号，3 天有效）"""
        token = self.get_access_token()
        with path.open("rb") as f:
            resp = requests.post(
                f"{_UPLOAD_TEMP_URL}?access_token={token}&type=image",
                files={"media": (path.name, f, "image/png")},
                timeout=30,
            )
        data = resp.json()
        if data.get("errcode"):
            raise WeChatError(data["errcode"], data.get("errmsg", "临时上传失败"))
        return {"media_id": data["media_id"], "permanent": False}

    def upload_permanent_image(self, path: Path) -> dict:
        """永久素材上传（需认证），失败自动降级"""
        if self._has_permanent is False:
            return self.upload_temp_image(path)
        token = self.get_access_token()
        with path.open("rb") as f:
            resp = requests.post(
                f"{_ADD_MATERIAL_URL}?access_token={token}&type=image",
                files={"media": (path.name, f, "image/png")},
                timeout=30,
            )
        data = resp.json()

        if data.get("errcode"):
            if data["errcode"] == _ERR_UNAUTHORIZED:
                self._has_permanent = False
                return self.upload_temp_image(path)
            raise WeChatError(data["errcode"], data.get("errmsg", "上传失败"))
        self._has_permanent = True
        return {"media_id": data["media_id"], "url": data.get("url", ""), "permanent": True}

    # ═══════════════════════════════════════════════════════════
    # 草稿 & 发布
    def create_newspic_draft(
        self,
        title: str,
        content_text: str,
        pic_media_ids: list[str],
    ) -> str:
        """
        创建「贴图」类型草稿（article_type = newspic）。

        官方 payload 结构：
          {
            "articles": [{
              "article_type": "newspic",
              "title": "...",
              "content": "纯文本",
              "image_info": {
                "image_list": [
                  {"image_media_id": "永久素材ID"},
                  ...
                ]
              }
            }]
          }
        """
        token = self.get_access_token()

        payload = {"articles": [{
            "article_type": "newspic",
            "title": title,
            "content": content_text,
            "image_info": {
                "image_list": [
                    {"image_media_id": mid}
                    for mid in pic_media_ids
                ]
            },
        }]}



        resp = requests.post(
            f"{_DRAFT_ADD_URL}?access_token={token}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=15,
        )
        data = resp.json()

        if data.get("errcode"):
            raise WeChatError(data["errcode"], data.get("errmsg", "创建贴图草稿失败"))
        return data["media_id"]

    def publish(self, media_id: str) -> str:
        """发布草稿 → 返回 publish_id"""
        token = self.get_access_token()
        resp = requests.post(
            f"{_PUBLISH_URL}?access_token={token}",
            data=json.dumps({"media_id": media_id}).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=15,
        )
        data = resp.json()
        if data.get("errcode"):
            raise WeChatError(data["errcode"], data.get("errmsg", "发布失败"))
        return data.get("publish_id", "")

    # ═══════════════════════════════════════════════════════════
    # 一键发布贴图
    # ═══════════════════════════════════════════════════════════

    def publish_cards(
        self,
        title: str,
        content_text: str,
        png_paths: list[Path],
    ) -> dict[str, Any]:
        """
        一键发布卡片组为「贴图」类型。

        流程：
          1. 上传图片为永久素材 → 获取 media_id 列表
          2. 创建 newspic 草稿（贴图）
          3. 发布

        48001 时自动降级为临时素材上传。
        """
        if not png_paths:
            raise ValueError("至少需要一张图片")

        result: dict[str, Any] = {"steps": [], "mode": "newspic"}
        steps = result["steps"]

        # 1. 上传所有图片为永久素材（pic_media_ids 要求永久素材 media_id）
        pic_media_ids: list[str] = []
        all_permanent = True
        for i, p in enumerate(png_paths):
            try:
                info = self.upload_permanent_image(p)
                pic_media_ids.append(info["media_id"])
                is_perm = info.get("permanent", False)
                if not is_perm:
                    all_permanent = False
                steps.append(f"图片 {i + 1}/{len(png_paths)} 上传完成（{'永久' if is_perm else '临时'}素材）")
            except WeChatError as e:
                if e.errcode == _ERR_UNAUTHORIZED:
                    steps.append(f"素材接口受限 ({e.errcode})，降级为临时素材")
                    return self._fallback_upload(png_paths, steps, result, start=i)
                raise

        # 如果没拿到永久素材，newspic 的 pic_media_ids 不接受临时 ID → 降级
        if not all_permanent:
            steps.append("⚠ 账号无永久素材权限，贴图需要永久素材。降级为临时素材上传")
            result["mode"] = "images_only"
            result["media_ids"] = pic_media_ids
            steps.append(f"{len(pic_media_ids)} 张图片已上传（临时素材，3天有效）")
            steps.append("请在公众号后台 → 新的创作 → 贴图，手动添加图片发布")
            return result

        # 2. 创建贴图草稿
        try:
            draft_id = self.create_newspic_draft(
                title=title,
                content_text=content_text,
                pic_media_ids=pic_media_ids,
            )
            result["draft_media_id"] = draft_id
            steps.append("贴图草稿创建完成")
        except WeChatError as e:
            if e.errcode == _ERR_UNAUTHORIZED:
                steps.append(f"草稿接口受限 ({e.errcode})，降级为素材上传")
                result["mode"] = "images_only"
                result["media_ids"] = pic_media_ids
                steps.append(f"{len(pic_media_ids)} 张图片已上传为素材，请在公众号后台手动创建贴图")
                return result
            raise

        # 3. 发布
        try:
            pub_id = self.publish(draft_id)
            result["publish_id"] = pub_id
            steps.append("贴图发布成功 ✓")
        except WeChatError as e:
            if e.errcode == _ERR_UNAUTHORIZED:
                steps.append(f"发布接口受限，草稿已保存（可在后台手动发布）")
                result["mode"] = "draft_only"
            else:
                raise

        return result

    def _fallback_upload(self, png_paths, steps, result, start=0):
        """降级模式：仅上传临时素材"""
        result["mode"] = "images_only"
        media_ids = []
        for i, p in enumerate(png_paths):
            if i < start:
                continue
            info = self.upload_temp_image(p)
            media_ids.append(info["media_id"])
            steps.append(f"图片 {i + 1}/{len(png_paths)} 临时素材上传完成")
        result["media_ids"] = media_ids
        steps.append(f"降级完成：{len(media_ids)} 张图片已上传（临时素材，3天有效）")
        steps.append("提示：认证公众号后可直接发布为贴图")
        return result


# ═══════════════════════════════════════════════════════════
# 贴图内容生成（微信公众号「贴图」类型 SEO 优化）
# ═══════════════════════════════════════════════════════════

_HL = re.compile(r'\[\[(.*?)\]\]')


def generate_seo_content(topic: dict) -> dict[str, str]:
    """
    生成微信公众号「贴图」类型的 SEO 内容。

    贴图（newspic）的 content 字段只支持纯文本，不支持 HTML。
    SEO 策略：
      - 标题：核心关键词 + 态度短句（≤30字，吸引点击）
      - 正文：精炼文案 + #话题标签#（关键词锚点）
      - 图片由 pic_media_ids 独立传入，不嵌入正文

    返回: {"title": "...", "content_text": "...", "page_count": N}
    """
    topic_name = topic["topic"]
    topic_en = topic.get("topic_en", "")
    pages = topic["pages"]
    category = ""

    # ── 提取每页一句话描述 ──
    captions: list[str] = []

    for page in pages:
        ptype = page.get("type", "")

        if ptype == "cover":
            subtitle = _clean(page.get("subtitle", ""))
            category = page.get("category_label", "")
            first_line = subtitle.split("——")[0].strip() if "——" in subtitle else subtitle.split("\n")[0].split("\\n")[0].strip()
            captions.append(first_line)

        elif ptype == "content":
            headings = [_clean(h) for h in page.get("heading_lines", [])]
            bullets = [_clean(b) for b in page.get("bullet_items", [])]
            heading = "".join(headings)
            if bullets:
                captions.append(f"{heading}：{bullets[0]}")
            else:
                captions.append(heading)

        elif ptype == "closing":
            lines = [_clean(l) for l in page.get("closing_lines", [])]
            captions.append("".join(lines))

        elif ptype == "quote":
            lines = [_clean(l) for l in page.get("quote_lines", [])]
            author = page.get("author", "")
            text = "".join(lines)
            captions.append(f"{text} —— {author}" if author else text)

        elif ptype == "poster":
            lines = [_clean(l) for l in page.get("headline_lines", [])]
            captions.append("".join(lines))

        elif ptype == "data":
            captions.append(_clean(page.get("heading", "")))

        else:
            captions.append("")

    # ── SEO 标题（贴图风格：短、有态度、关键词前置）──
    title = f"{topic_name}｜{captions[0]}" if captions and captions[0] else topic_name
    if len(title) > 30:
        title = title[:28] + "…"

    # ── 贴图纯文本正文 ──
    text_parts: list[str] = []

    # 精炼文案（每页一句话）
    for caption in captions:
        if caption:
            text_parts.append(caption)

    # 空行分隔
    text_parts.append("")

    # #话题标签#（SEO 长尾关键词）
    tags = _build_tags(topic_name, category, topic_en)
    if tags:
        text_parts.append(" ".join(f"#{t}#" for t in tags))

    return {
        "title": title,
        "content_text": "\n".join(text_parts),
        "page_count": len(pages),
    }


def _clean(text: str) -> str:
    """清理高亮标记"""
    return _HL.sub(r'\1', text)


def _build_tags(topic_name, category, topic_en):
    """生成 SEO 话题标签（去重、去空）"""
    raw = [topic_name, category, "知识卡片", "思维模型", topic_en, "AI Card"]
    seen = set()
    tags = []
    for t in raw:
        t = t.strip()
        if t and t not in seen:
            seen.add(t)
            tags.append(t)
    return tags



# ═══════════════════════════════════════════════════════════
# CLI 入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

    try:
        pub = WeChatPublisher()
        token = pub.get_access_token()
        print(f"✓ access_token 获取成功: {token[:16]}...")
    except Exception as e:
        print(f"✗ {e}")
