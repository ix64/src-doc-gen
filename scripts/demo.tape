# Record TUI demo GIF for README.
#
# Dependencies:
#   - vhs    >= 0.7    https://github.com/charmbracelet/vhs
#   - ttyd   >= 1.7    https://github.com/tsl0922/ttyd
#   - ffmpeg >= 6      https://ffmpeg.org
#
# Usage (run from repo root):
#   vhs scripts/demo.tape
#
# Output: docs/images/tui-demo.gif

Output docs/images/tui-demo.gif

Require srcdocgen

Set Shell "bash"
Set FontSize 18
Set FontFamily "Noto Sans Mono CJK SC"
Set Width 1200
Set Height 680
Set Padding 16
Set Framerate 24
Set PlaybackSpeed 1.5
Set TypingSpeed 40ms
Set Theme "Molokai"
Set WindowBar Colorful
Set WindowBarSize 40

Hide
Type `unset NO_COLOR; export TERM=xterm-256color COLORTERM=truecolor; export PATH="$PWD/.venv/bin:$PATH"` Enter
Sleep 500ms
Type `cd /tmp && rm -rf demo-project && mkdir demo-project && cd demo-project` Enter
Sleep 300ms
Type `git init && git commit --allow-empty -m "init"` Enter
Sleep 300ms

# Create demo Python files
Type `mkdir -p src tests` Enter
Sleep 200ms

Type @0ms `cat > src/app.py << 'PYEOF'`
Enter
Type @0ms `from flask import Flask, jsonify, request`
Enter
Type @0ms `from .models import UserService`
Enter
Type @0ms ``
Enter
Type @0ms `app = Flask(__name__)`
Enter
Type @0ms `user_service = UserService()`
Enter
Type @0ms ``
Enter
Type @0ms ``
Enter
Type @0ms `@app.route("/api/users", methods=["GET"])`
Enter
Type @0ms `def list_users():`
Enter
Type @0ms `    page = request.args.get("page", 1, type=int)`
Enter
Type @0ms `    per_page = request.args.get("per_page", 20, type=int)`
Enter
Type @0ms `    users = user_service.list_users(page=page, per_page=per_page)`
Enter
Type @0ms `    return jsonify({"users": users, "page": page})`
Enter
Type @0ms ``
Enter
Type @0ms ``
Enter
Type @0ms `@app.route("/api/users/<int:user_id>", methods=["GET"])`
Enter
Type @0ms `def get_user(user_id: int):`
Enter
Type @0ms `    # 根据用户 ID 查询用户信息`
Enter
Type @0ms `    user = user_service.get_user(user_id)`
Enter
Type @0ms `    if user is None:`
Enter
Type @0ms `        return jsonify({"error": "用户不存在"}), 404`
Enter
Type @0ms `    return jsonify(user)`
Enter
Type @0ms ``
Enter
Type @0ms ``
Enter
Type @0ms `@app.route("/api/users", methods=["POST"])`
Enter
Type @0ms `def create_user():`
Enter
Type @0ms `    data = request.get_json()`
Enter
Type @0ms `    user = user_service.create_user(data)`
Enter
Type @0ms `    return jsonify(user), 201`
Enter
Type @0ms `PYEOF`
Enter
Sleep 200ms

Type @0ms `cat > src/models.py << 'PYEOF'`
Enter
Type @0ms `"""用户数据模型和服务层"""`
Enter
Type @0ms `from dataclasses import dataclass, field`
Enter
Type @0ms `from datetime import datetime`
Enter
Type @0ms ``
Enter
Type @0ms ``
Enter
Type @0ms `@dataclass`
Enter
Type @0ms `class User:`
Enter
Type @0ms `    id: int`
Enter
Type @0ms `    name: str`
Enter
Type @0ms `    email: str`
Enter
Type @0ms `    created_at: datetime = field(default_factory=datetime.now)`
Enter
Type @0ms ``
Enter
Type @0ms ``
Enter
Type @0ms `class UserService:`
Enter
Type @0ms `    def __init__(self):`
Enter
Type @0ms `        self._users: dict[int, User] = {}`
Enter
Type @0ms `        self._next_id = 1`
Enter
Type @0ms ``
Enter
Type @0ms `    def list_users(self, page: int = 1, per_page: int = 20) -> list[dict]:`
Enter
Type @0ms `        users = sorted(self._users.values(), key=lambda u: u.id)`
Enter
Type @0ms `        start = (page - 1) * per_page`
Enter
Type @0ms `        return [self._to_dict(u) for u in users[start:start + per_page]]`
Enter
Type @0ms ``
Enter
Type @0ms `    def get_user(self, user_id: int) -> dict | None:`
Enter
Type @0ms `        user = self._users.get(user_id)`
Enter
Type @0ms `        return self._to_dict(user) if user else None`
Enter
Type @0ms ``
Enter
Type @0ms `    def create_user(self, data: dict) -> dict:`
Enter
Type @0ms `        user = User(id=self._next_id, name=data["name"], email=data["email"])`
Enter
Type @0ms `        self._users[user.id] = user`
Enter
Type @0ms `        self._next_id += 1`
Enter
Type @0ms `        return self._to_dict(user)`
Enter
Type @0ms ``
Enter
Type @0ms `    @staticmethod`
Enter
Type @0ms `    def _to_dict(user: User) -> dict:`
Enter
Type @0ms `        return {"id": user.id, "name": user.name, "email": user.email}`
Enter
Type @0ms `PYEOF`
Enter
Sleep 200ms

Type @0ms `cat > src/config.py << 'PYEOF'`
Enter
Type @0ms `import os`
Enter
Type @0ms ``
Enter
Type @0ms ``
Enter
Type @0ms `# 应用配置`
Enter
Type @0ms `DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///app.db")`
Enter
Type @0ms `SECRET_KEY = os.getenv("SECRET_KEY", "dev-key")`
Enter
Type @0ms `DEBUG = os.getenv("DEBUG", "false").lower() == "true"`
Enter
Type @0ms `PYEOF`
Enter
Sleep 200ms

Type @0ms `cat > tests/test_app.py << 'PYEOF'`
Enter
Type @0ms `import pytest`
Enter
Type @0ms `from src.models import UserService`
Enter
Type @0ms ``
Enter
Type @0ms `def test_create_user():`
Enter
Type @0ms `    service = UserService()`
Enter
Type @0ms `    user = service.create_user({"name": "test", "email": "test@example.com"})`
Enter
Type @0ms `    assert user["name"] == "test"`
Enter
Type @0ms `PYEOF`
Enter
Sleep 200ms

Type @0ms `cat > requirements.txt << 'PYEOF'`
Enter
Type @0ms `flask==3.0.0`
Enter
Type @0ms `gunicorn==21.2.0`
Enter
Type @0ms `PYEOF`
Enter
Sleep 200ms

Type `git add -A && git commit -m "init project"` Enter
Sleep 500ms
Type "clear" Enter
Sleep 300ms

Show

# Step 1: init-config
Type "srcdocgen init-config --template python --software-name '示例管理系统' --software-version 'V1.0'"
Sleep 800ms
Enter
Sleep 1.5s

# Step 2: launch TUI
Type "srcdocgen"
Sleep 800ms
Enter
Sleep 3s

# Browse through files
Down
Sleep 600ms
Down
Sleep 600ms
Down
Sleep 600ms
Down
Sleep 600ms
Up
Sleep 600ms
Up
Sleep 600ms

# Preview a file
Enter
Sleep 2s

# Scroll preview
Down 3
Sleep 800ms
Down 3
Sleep 800ms

# Close preview
Escape
Sleep 1s

# Toggle exclude a file (tests should already be excluded, try toggling config.py)
Down
Sleep 400ms
Down
Sleep 400ms

# Toggle status with Space
Space
Sleep 1s

# Generate
Type "g"
Sleep 3s

# Close dialog
Enter
Sleep 1.5s

# Quit
Escape
Sleep 1s

# Show output
Type "ls -la softdoc/"
Sleep 500ms
Enter
Sleep 2s
