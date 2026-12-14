import os
from pathlib import Path

from flask import Flask, send_from_directory, session, jsonify
from sqlalchemy import text
from werkzeug.exceptions import RequestEntityTooLarge

from .config import Config
from .extensions import db, cors
from .models import User  # noqa: F401  # ensure models are registered
from .routes import pages_bp, auth_bp, detect_bp, admin_bp, user_bp
from .services.yolo_service import YoloService


def create_app():
    app = Flask(__name__, static_folder='static', template_folder='templates')
    app.config.from_object(Config)

    # 额外放两个路径给工具函数用
    app.config['PROJECT_ROOT'] = Path(Config.ROOT)
    app.config['BACKEND_DIR'] = Path(Config.BASE_DIR)

    # init extensions
    db.init_app(app)
    cors.init_app(app, supports_credentials=True, resources={
        r"/api/*": {
            "origins": [
                "http://localhost:3000",
                "http://127.0.0.1:3000",
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "http://localhost:5174",
                "http://127.0.0.1:5174",
                "http://localhost:5001",
                "http://127.0.0.1:5001",
                "http://192.168.31.190:5001"
            ],
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
            "supports_credentials": True,
            "max_age": 3600
        }
    })

    # 为所有请求启用永久会话
    @app.before_request
    def make_session_permanent():
        session.permanent = True

    # uploads dir
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'results'), exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'realtime'), exist_ok=True)
    os.makedirs(os.path.join(app.config['BACKEND_DIR'], 'instance'), exist_ok=True)

    # 加载迁移后的 YOLOv8 四分类检测模型，routes 通过 app.extensions 使用。
    app.extensions['yolo'] = YoloService(
        model_path=Config.YOLO_MODEL_PATH,
        project_root=Config.ROOT,
        confidence=Config.YOLO_CONFIDENCE,
        iou=Config.YOLO_IOU,
        confirm_frames=Config.REALTIME_CONFIRM_FRAMES,
        record_cooldown=Config.REALTIME_RECORD_COOLDOWN,
    )

    # register blueprints
    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp, url_prefix='/api')
    app.register_blueprint(detect_bp, url_prefix='/api')
    app.register_blueprint(admin_bp, url_prefix='/api')
    app.register_blueprint(user_bp, url_prefix='/api')

    @app.route('/uploads/<filename>')
    def uploaded_file(filename):
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_error):
        return jsonify({
            'status': 'error',
            'message': '上传内容过大，请减少文件数量或压缩图片后重试（总大小不超过 30MB）'
        }), 413

    # init db & default admin
    with app.app_context():
        db.create_all()

        # SQLite 轻量迁移：补充 users 表的 is_active 字段
        try:
            if str(app.config['SQLALCHEMY_DATABASE_URI']).startswith('sqlite:///'):
                columns = db.session.execute(text("PRAGMA table_info(user)")).fetchall()
                column_names = {col[1] for col in columns}
                if 'is_active' not in column_names:
                    db.session.execute(text("ALTER TABLE user ADD COLUMN is_active BOOLEAN DEFAULT 1"))
                    db.session.execute(text("UPDATE user SET is_active = 1 WHERE is_active IS NULL"))
                    db.session.commit()
                    print("✓ 已为 user 表补充 is_active 字段")
        except Exception as e:
            db.session.rollback()
            print(f"✗ 初始化 is_active 字段失败: {str(e)}")
        
        # 检查管理员用户是否存在
        admin_username = os.environ.get('ADMIN_USERNAME', 'admin')
        admin = User.query.filter_by(username=admin_username).first()

        if not admin:
            # 不再内置默认管理员密码：仅当设置了环境变量 ADMIN_PASSWORD（至少 8 位）时才创建管理员
            admin_password = os.environ.get('ADMIN_PASSWORD', '')
            if len(admin_password) < 8:
                print("ℹ 未创建管理员：请设置环境变量 ADMIN_PASSWORD（至少 8 位，可选 ADMIN_USERNAME，默认 admin）后重启")
            else:
                print("→ 根据环境变量创建管理员用户...")
                try:
                    admin = User(username=admin_username, email='admin@example.com', is_admin=True)
                    admin.set_password(admin_password)
                    db.session.add(admin)
                    db.session.commit()
                    print(f"✓ 管理员用户已创建: username={admin_username}")
                except Exception as e:
                    print(f"✗ 创建管理员用户失败: {str(e)}")
                    db.session.rollback()
        else:
            print(f"✓ 管理员用户已存在: username={admin_username}")

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=False, host='0.0.0.0', port=5001)
