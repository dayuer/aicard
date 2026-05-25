"""
AI Card 本地预览服务器

基于 http.server，提供：
1. 作品馆 Gallery 静态页面
2. /api/palettes — 返回全部配色方案
3. /api/render — 按需即时渲染（topic_id + palette_id → SVG 数组）
4. /api/publish — 一键发布到微信公众号
5. /api/publish/status — 微信连接状态
6. 静态文件服务（web/）

启动：python3 scripts/preview_server.py [--port 8000]
"""

import json
import os
import sys
import tempfile
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# 路径常量
_SCRIPTS_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPTS_DIR.parent
_WEB_DIR = _PROJECT_ROOT / "web"

# 将项目根加入 sys.path 以支持 scripts 包导入
sys.path.insert(0, str(_PROJECT_ROOT))

# 加载 .env（如果存在）
_env_path = _PROJECT_ROOT / ".env"
if _env_path.exists():
    for line in _env_path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


class PreviewHandler(SimpleHTTPRequestHandler):
    """带 API 端点的增强静态文件服务器"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(_WEB_DIR), **kwargs)

    # ── GET 路由 ──

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/palettes":
            self._handle_palettes()
        elif path == "/api/render":
            qs = parse_qs(parsed.query)
            self._handle_render(qs)
        elif path == "/api/topics":
            self._handle_topics()
        elif path == "/api/publish/status":
            self._handle_publish_status()
        else:
            super().do_GET()

    # ── POST 路由 ──

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/publish":
            self._handle_publish()
        else:
            self.send_error(404, "Not Found")

    # ── JSON 响应 ──

    def _json_response(self, data, status=200):
        """发送 JSON 响应"""
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        """读取 POST 请求的 JSON body"""
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    # ── 配色方案 API ──

    def _handle_palettes(self):
        from scripts.design_system import PALETTES
        palettes = [
            {
                "id": p.id,
                "name": p.name,
                "mode": p.mode,
                "background": p.background,
                "foreground": p.foreground,
                "accent": p.accent,
                "muted": p.muted,
            }
            for p in PALETTES.values()
        ]
        self._json_response(palettes)

    # ── 主题列表 API ──

    def _handle_topics(self):
        from scripts.topic_loader import topic_summary
        self._json_response(topic_summary())

    # ── 按需渲染 API ──

    def _handle_render(self, qs):
        topic_id = qs.get("topic_id", [None])[0]
        palette_id = qs.get("palette_id", [None])[0]

        if not topic_id:
            self._json_response({"error": "缺少 topic_id 参数"}, 400)
            return

        from scripts.topic_loader import get_topic
        topic = get_topic(topic_id)
        if not topic:
            self._json_response({"error": f"未知主题: {topic_id}"}, 404)
            return

        if not palette_id:
            palette_id = topic.get("palette_id", "dark_amber")

        from scripts.template_engine import render_card_set

        try:
            svgs = render_card_set(
                topic=topic["topic"],
                category_id=topic["category_id"],
                scenario_id=topic["scenario_id"],
                pages=topic["pages"],
                palette_id=palette_id,
            )
            self._json_response({
                "topic_id": topic_id,
                "palette_id": palette_id,
                "page_count": len(svgs),
                "svgs": svgs,
            })
        except Exception as e:
            self._json_response({"error": f"渲染失败: {str(e)}"}, 500)

    # ── 微信发布状态 API ──

    def _handle_publish_status(self):
        """返回微信公众号连接状态"""
        appid = os.getenv("WECHAT_APPID", "")
        secret = os.getenv("WECHAT_SECRET", "")

        if not appid or not secret:
            self._json_response({
                "connected": False,
                "message": "未配置微信凭证。请在 .env 中设置 WECHAT_APPID 和 WECHAT_SECRET",
            })
            return

        try:
            from scripts.wechat_publisher import WeChatPublisher
            pub = WeChatPublisher(appid, secret)
            token = pub.get_access_token()
            self._json_response({
                "connected": True,
                "message": f"已连接（token: {token[:8]}...）",
                "appid": appid[:6] + "****",
            })
        except Exception as e:
            self._json_response({
                "connected": False,
                "message": f"连接失败: {str(e)}",
            })

    # ── 微信发布 API ──

    def _handle_publish(self):
        """
        一键发布到微信公众号。

        POST Body:
          {
            "topic_id": "first_principles",
            "palette_id": "dark_amber"
          }
        """
        try:
            body = self._read_json_body()
        except Exception:
            self._json_response({"error": "无效的 JSON 请求体"}, 400)
            return

        topic_id = body.get("topic_id")
        palette_id = body.get("palette_id")

        if not topic_id:
            self._json_response({"error": "缺少 topic_id"}, 400)
            return

        # 加载主题
        from scripts.topic_loader import get_topic
        topic = get_topic(topic_id)
        if not topic:
            self._json_response({"error": f"未知主题: {topic_id}"}, 404)
            return

        if not palette_id:
            palette_id = topic.get("palette_id", "dark_amber")

        # 检查微信凭证
        appid = os.getenv("WECHAT_APPID", "")
        secret = os.getenv("WECHAT_SECRET", "")
        if not appid or not secret:
            self._json_response({
                "error": "未配置微信凭证。请在 .env 中设置 WECHAT_APPID 和 WECHAT_SECRET"
            }, 400)
            return

        try:
            result = self._do_publish(topic, palette_id, appid, secret)
            self._json_response(result)
        except Exception as e:
            self._json_response({"error": str(e)}, 500)

    def _do_publish(
        self,
        topic: dict,
        palette_id: str,
        appid: str,
        secret: str,
    ) -> dict:
        """
        渲染 PNG → 生成 SEO 内容 → 上传图文到公众号。
        """
        import cairosvg
        from scripts.template_engine import render_card_set
        from scripts.wechat_publisher import WeChatPublisher, generate_seo_content

        tid = topic["id"]
        topic_name = topic["topic"]
        pages = topic["pages"]

        steps: list[str] = []

        # 1. 渲染 SVG
        svgs = render_card_set(
            topic=topic_name,
            category_id=topic["category_id"],
            scenario_id=topic["scenario_id"],
            pages=pages,
            palette_id=palette_id,
        )
        steps.append(f"SVG 渲染完成: {len(svgs)} 页")

        # 2. SVG → PNG（临时目录）
        png_paths: list[Path] = []
        tmp_dir = Path(tempfile.mkdtemp(prefix=f"aicard_{tid}_"))

        for i, svg_str in enumerate(svgs):
            svg_path = tmp_dir / f"page_{i + 1:02d}.svg"
            png_path = tmp_dir / f"page_{i + 1:02d}.png"
            svg_path.write_text(svg_str, encoding="utf-8")
            cairosvg.svg2png(
                url=str(svg_path),
                write_to=str(png_path),
                scale=300 / 96,
            )
            png_paths.append(png_path)

        steps.append(f"PNG 渲染完成: {len(png_paths)} 张 (300dpi)")

        # 3. 生成贴图 SEO 内容
        seo = generate_seo_content(topic)
        steps.append(f"SEO 内容生成完成: 「{seo['title']}」")

        # 4. 上传 + 发布贴图
        publisher = WeChatPublisher(appid, secret)
        pub_result = publisher.publish_cards(
            title=seo["title"],
            content_text=seo["content_text"],
            png_paths=png_paths,
        )
        steps.extend(pub_result.get("steps", []))

        # 5. 清理临时文件
        for f in tmp_dir.iterdir():
            f.unlink()
        tmp_dir.rmdir()

        return {
            "status": "ok",
            "topic_id": tid,
            "topic": topic_name,
            "palette_id": palette_id,
            "page_count": len(png_paths),
            "seo_title": seo["title"],
            "mode": pub_result.get("mode", "newspic"),
            "steps": steps,
        }

    def log_message(self, format, *args):
        """静音 API 日志"""
        if "/api/" not in str(args[0]):
            super().log_message(format, *args)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="AI Card 预览服务器")
    parser.add_argument("--port", type=int, default=8000, help="端口号")
    parser.add_argument("--host", type=str, default="localhost", help="绑定地址")
    args = parser.parse_args()

    server = HTTPServer((args.host, args.port), PreviewHandler)

    # 微信连接状态
    wx_status = "✓ 已配置" if os.getenv("WECHAT_APPID") else "✗ 未配置（.env）"

    print(f"\n  🎴 AI Card Preview Server")
    print(f"  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"  作品馆:   http://localhost:{args.port}/")
    print(f"  配色 API: http://localhost:{args.port}/api/palettes")
    print(f"  渲染 API: http://localhost:{args.port}/api/render?topic_id=xxx")
    print(f"  发布 API: POST http://localhost:{args.port}/api/publish")
    print(f"  微信状态: {wx_status}")
    print(f"  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        server.server_close()


if __name__ == "__main__":
    main()
