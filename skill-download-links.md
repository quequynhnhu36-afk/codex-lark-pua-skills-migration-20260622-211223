# Codex Skill Migration Download Links

用途：给智能体迁移本机常用技能。优先迁移飞书 CLI / Lark skills，其次迁移 PUA skills；暂不迁移海纳川、BHAP、EHS 专项技能。

GitHub 仓库：

- https://github.com/quequynhnhu36-afk/codex-lark-pua-skills-migration-20260622-211223

## 直接下载链接

- 完整包 ZIP：
  https://github.com/quequynhnhu36-afk/codex-lark-pua-skills-migration-20260622-211223/raw/main/lark-pua-skills-bundle.zip
- 完整包 TAR.GZ：
  https://github.com/quequynhnhu36-afk/codex-lark-pua-skills-migration-20260622-211223/raw/main/lark-pua-skills-bundle.tar.gz
- 仅飞书 Lark skills：
  https://github.com/quequynhnhu36-afk/codex-lark-pua-skills-migration-20260622-211223/raw/main/lark-skills.tar.gz
- 仅 PUA skills：
  https://github.com/quequynhnhu36-afk/codex-lark-pua-skills-migration-20260622-211223/raw/main/pua-skills.tar.gz
- SHA256 校验文件：
  https://github.com/quequynhnhu36-afk/codex-lark-pua-skills-migration-20260622-211223/raw/main/SHA256SUMS.txt

## Agent 下载命令

```bash
curl -L -o lark-pua-skills-bundle.zip \
  "https://github.com/quequynhnhu36-afk/codex-lark-pua-skills-migration-20260622-211223/raw/main/lark-pua-skills-bundle.zip"

curl -L -o SHA256SUMS.txt \
  "https://github.com/quequynhnhu36-afk/codex-lark-pua-skills-migration-20260622-211223/raw/main/SHA256SUMS.txt"

shasum -a 256 -c SHA256SUMS.txt
```

## 包含内容

飞书 / Lark 全套技能：

- `lark-*` from `/Users/tommy-jr/.agents/skills/lark-*`
- 共 27 个飞书技能目录，覆盖文档、云盘、Base、多维表格、IM、日历、通讯录、邮件、审批、任务、会议、白板、Wiki、OpenAPI 探索和工作流。

PUA 技能：

- `pua`, `pua-en`, `pua-ja` from `/Users/tommy-jr/.codex/pua/codex/`
- `pua`, `p7`, `p9`, `p10`, `pro`, `pua-loop`, `shot`, `yes`, `mama` from `/Users/tommy-jr/.codex/pua/skills/`

总计：39 个 `SKILL.md`。

## 明确排除

未包含：

- `bhap-ehs`
- `hainachuan-ppt`
- 任何海纳川 / BHAP / EHS 专项 skill
- secrets、env、token、dashboard URL、SSH key、登录态

## 安装建议

```bash
mkdir -p ~/.agents/skills ~/.codex/pua/codex ~/.codex/pua/skills

curl -L -o lark-pua-skills-bundle.zip \
  "https://github.com/quequynhnhu36-afk/codex-lark-pua-skills-migration-20260622-211223/raw/main/lark-pua-skills-bundle.zip"

unzip lark-pua-skills-bundle.zip -d /tmp/lark-pua-skills
cp -R /tmp/lark-pua-skills/lark/lark-* ~/.agents/skills/
cp -R /tmp/lark-pua-skills/pua/codex/* ~/.codex/pua/codex/
cp -R /tmp/lark-pua-skills/pua/skills/* ~/.codex/pua/skills/
```

## 使用规则

- 每个 skill 使用前先完整读取它的 `SKILL.md`。
- 如果 `SKILL.md` 引用了 `references/`、`scripts/`、`assets/` 或 `templates/`，按说明继续读取对应文件。
- 目标机器需要自己安装并登录 `lark-cli`；不要从原机器复制飞书登录态或密钥。
- 迁移后建议新开一个 Codex/智能体会话，让 skill 自动发现更稳定。

## SHA256

```text
77a1dde796c627c5451118f180a99497ad988ddff6827fb82b6f3f1468c03a35  lark-pua-skills-bundle.tar.gz
bf8d85842536b27c3300500884d6708d628689ab4bd8dd14584f0cead204bd99  lark-skills.tar.gz
72130b2080ed560524b639268c22ab4a3bed85a5683350ae72a8eb0d64507b29  pua-skills.tar.gz
5142a3f3f8ab4765afce0647dd1da60fa5186f1f62a619109a98537a6e6e84b1  lark-pua-skills-bundle.zip
```
