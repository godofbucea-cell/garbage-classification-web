import secrets
import os
from pathlib import Path


class Config:
    """
    统一管理配置（论文里也好写）：
    - 路径（项目根、YOLO26m 权重、uploads、db）
    - Flask/SQLAlchemy 配置
    """

    FILE = Path(__file__).resolve()

    # config.py 位于 <project>/garbage_classification/backend/。
    # 由当前文件位置推导项目根路径。
    ROOT = FILE.parents[2]
    BASE_DIR = FILE.parent  # backend/

    # YOLO26m 四分类检测模型。可在部署时通过环境变量 YOLO_MODEL_PATH 替换权重。
    MODEL_TRAINING_DIR = ROOT / 'model_training'
    YOLO_MODEL_PATH = Path(os.environ.get(
        'YOLO_MODEL_PATH',
        MODEL_TRAINING_DIR / 'runs' / 'detect' / 'waste4class_26m' / 'weights' / 'best.pt'
    )).resolve()
    YOLO_CONFIDENCE = float(os.environ.get('YOLO_CONFIDENCE', '0.20'))
    YOLO_IOU = float(os.environ.get('YOLO_IOU', '0.60'))
    REALTIME_CONFIRM_FRAMES = int(os.environ.get('REALTIME_CONFIRM_FRAMES', '3'))
    REALTIME_RECORD_COOLDOWN = float(os.environ.get('REALTIME_RECORD_COOLDOWN', '2.5'))

    # Flask
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(32)  # 未设置时每次启动随机生成
    # 请求体总大小限制（用于批量上传）；单张大小由业务逻辑单独限制
    MAX_CONTENT_LENGTH = 30 * 1024 * 1024  # 30MB
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

    # JWT 配置
    JWT_SECRET = os.environ.get('JWT_SECRET') or secrets.token_hex(32)  # 未设置时每次启动随机生成，重启后旧 token 失效
    JWT_EXPIRATION = 24 * 60 * 60  # 24小时
    JWT_EXPIRATION_REMEMBER = 7 * 24 * 60 * 60  # 7天（记住我）

    # 上传目录：统一走项目根 uploads
    UPLOAD_FOLDER = str(ROOT / 'uploads')

    # SQLite（固定到 backend/instance 下）
    DB_PATH = str(BASE_DIR / 'instance' / 'garbage_classification.db')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or f"sqlite:///{DB_PATH}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session 配置
    PERMANENT_SESSION_LIFETIME = 24 * 60 * 60  # 24小时
    SESSION_COOKIE_SECURE = False  # 开发环境设为False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'  # 防止CSRF，允许same-site请求
    SESSION_COOKIE_NAME = 'gc_session'
