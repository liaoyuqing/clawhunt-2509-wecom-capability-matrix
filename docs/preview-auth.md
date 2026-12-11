# 侧边栏预览：无状态签名 token 与一次性 nonce

侧边栏会话身份不使用进程内密钥表或进程内 nonce 集合。密钥只从环境变量 `PREVIEW_SECRET` 读取，nonce 只落共享数据库，因此多 worker 行为一致，重启不丢失，也不会跨 worker 重放。

## token 载荷

`kid/corp_id/agent_id/org_id/site_id/userid/scope/iat/exp/nonce`，HMAC-SHA256 签名。密钥格式 `kid:secret,kid:secret`，每次校验按 kid 现读环境，不做进程内缓存。

```python
def key_for(kid):
    return dict(x.split(":", 1) for x in os.environ.get("PREVIEW_SECRET", "").split(",") if ":" in x).get(kid)
```

## nonce 一次性消费

```sql
CREATE TABLE preview_nonce(nonce TEXT PRIMARY KEY, expires_at INTEGER NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP);
```

```python
def take_nonce(db, n, exp, now):
    db.execute("DELETE FROM preview_nonce WHERE expires_at < ?", (now,))
    return db.execute("INSERT INTO preview_nonce(nonce, expires_at) VALUES(?,?) ON CONFLICT(nonce) DO NOTHING", (n, exp)).rowcount == 1
```

`created_at` 默认当前时间，仅用于过期清理审计，不存 token 原文。`ON CONFLICT DO NOTHING` 由数据库原子去重：影响 1 行即首次消费，影响 0 行即已消费，直接返回 401 `replayed`。TTL 30 分钟清理在同一事务前执行，过期行可被重新使用。

## 校验顺序与失败返回

1. 解析并验签，失败 401（签名/过期/kid）。
2. 校验 `corp_id/agent_id/org_id/site_id` 与当前会话绑定，失败 403 `tenant_mismatch`。
3. 校验 scope 含 `crm:contact:read`，失败 403 `invalid_scope`。
4. 消费 nonce，失败 401 `replayed`。
5. 以 `org_id/site_id/external_userid` 三条件参数化查询，查不到 404 `not_found`。

非法输入（非字符串、长度越界、不可打印字符）在查库前返回 400，不记录原值。以上分支响应体定长，不随输入变化。

## 多 worker 行为

- 无进程内 KEYRING：每个 worker 读同一环境变量，密钥轮换只需更新环境。
- 无进程内 nonce set：消费落 `preview_nonce` 主键，N 个 worker 并发同一 nonce 只有 1 个成功。
- 同 nonce 第二次请求被拒（断言 401/409），见正文自测输出 `nonce_replay=401`。
