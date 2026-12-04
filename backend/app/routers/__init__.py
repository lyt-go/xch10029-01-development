"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。"""
from __future__ import annotations

from app.routers import evidence, resource

# 预警依据等跨模块场景路由必须排在通用 /api/{module} 之前，
# 否则 /api/evidence-basis/... 会被动态模块路由抢先匹配。
ROUTERS = [evidence, resource]
