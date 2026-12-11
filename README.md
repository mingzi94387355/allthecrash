# allthecrash

**整活模组生成工具：加载任意模组就崩溃修复就崩溃就修复……**

这是 [allcrash](../allcrash-neoforge1.21.1) 的独立套娃版本，专门生成一整条
「互相打架」的模组链：

```
level 0: allthecrash
level 1: allthecrashfix
level 2: allthecrashfixcrash
level 3: allthecrashfixcrashfix
...
level 7: allthecrashfixcrashfixcrashfixcrashfix
level 8: supercrash              <- 每 8 个后缀压缩成一个 super
level 9: supercrashfix
...
level 16: supersupercrash
level 64: hypercrash             <- 每 8 个 super 压缩成一个 hyper
level 72: hypersupercrash
level 128: hyperhypercrash
level 512: ultracrash            <- 每 8 个 hyper 压缩成一个 ultra
level 520: ultracrashfix
...
level 1720: ultra3hyper2super7crash           <- 1728 层链
level 1727: ultra3hyper2super7crashfixcrashfixcrashfixcrashfix
```

命名规则：`allthecrash` 后面交替追加 `fix` / `crash`；后缀数量到 8 的倍数时，
每 8 个后缀压缩成一个 `super` 前缀；再往上 **每 8 个 `super` 压缩成一个
`hyper`**，每 8 个 `hyper` 压缩成一个 `ultra`，之后还有 `mega`、`giga`、
`tera`……依次递进。所以：第 8 级 = `supercrash`、第 16 级 =
`supersupercrash`、第 64 级 = `hypercrash`、第 128 级 = `hyperhypercrash`、
第 512 级 = `ultracrash`。偶数级是「崩溃」型，奇数级是「修复」型。

FML 要求 mod id 匹配 `^[a-z][a-z0-9_]{1,63}$`（最长 64 字符）。重复词写到超长时
改用「词+数量」的计数形式，例如 `super7crash`（7 个 super）、
`ultra3hyper2super7crash`（3 ultra + 2 hyper + 7 super）；整条 1728 层链
（0..1727）的所有 mod id 都合法且唯一（最长 62 字符）。

## 玩法（链式规则）

- 每一级都**退避**给上一级：只要装了下一级模组，本级就不动手，由下一级决定。
  （`allthecrashfix` 专门打 `allthecrash`，`allthecrashfixcrash` 专门打
  `allthecrashfix`，`supercrash` 打 `allthecrash···fix` ……）
- 装到的最**高级**的模组说了算：**偶数级 = 崩溃，奇数级 = 修复（不崩）**。
- 崩溃只对**配置列表中的模组**生效：每级模组都有 `crash_mod` 配置项
  （见下面「配置」），**默认检测机械动力 `create`**——列表里的模组装了才会崩，
  没装就只是安静地放你一马。
- 真的崩溃时：打开默认浏览器播放 **Never Gonna Give You Up**
  （<https://www.bilibili.com/video/BV1GJ411x7h7/>），然后再抛异常，
  所以经典崩溃界面也会出现。

装个例子（默认配置 `crash_mod = ["create"]`）：

| 安装的 mods | 结果 |
|---|---|
| 只有 `allthecrash`（没装 Create） | 不崩（没检测到） |
| `allthecrash` + 机械动力 Create | 崩溃 + 浏览器放歌 |
| 再加 `allthecrashfix` | 修复成功，不崩 |
| 再加 `allthecrashfixcrash` | 又崩了 + 放歌 |
| 再加 `allthecrashfixcrashfix` | 又不崩 |
| …… | 无限套娃 |
| 到 `supercrash` | 崩 + 放歌（名字还变酷了） |

> 整活用途：别往公开服务器上放，别整朋友太狠（人家浏览器会突然响起来）。

## 配置（崩溃模组列表）

每一级模组都有自己的配置（NeoForge `ModConfig`，文件在
`config/<modid>-common.toml`），键名为 `crash_mod`：

```toml
# 加载这些模组就崩溃。默认检测机械动力 create。
crash_mod = ["create"]
```

- 默认值 `["create"]`（机械动力）。想检测别的模组，改这个列表即可，
  例如 `crash_mod = ["create", "jei"]`。
- 只有**决定崩溃的那一级**（装到的最高级模组）的配置会生效，其余级别的配置
  只在它们退避前被忽略。
- 列表里没有任何已安装的模组时，该级什么都不做（日志里会写
  「没有检测到配置中的崩溃模组」）。

## 快速开始

```powershell
# 1) 生成 0..9 级的模组工程（可选 --levels 16 到 supersupercrash）
python generate.py --levels 9

# 2) 快速构建（javac，几秒钟，产物在 dist\）
python massbuild.py --levels 9
#   .\build.ps1                 # 同样走 massbuild，自动找 JDK 21
#   .\build.ps1 -Gradle         # 用 Gradle 逐个构建模块（慢，但和 nomods 一个套路）

# 3) 把 dist\ 里的 jar 往 run/mods 或正式客户端的 mods 文件夹里放
```

生成的 jar 每个就是一个独立的 NeoForge 1.21.1 模组（`allthecrash-….jar`、
`allthecrashfix-….jar`、`supercrash-….jar` ……），装到哪一级，链就走到哪一级。

### 构建超大链（例如完整的 1728 层）

```powershell
# massbuild 不需要为每一级生成 Gradle 模块：它直接在临时工作区渲染源码，
# 一次 javac 编译、逐个打包。
python massbuild.py --levels 1727 --force --classpath <已有的 compile-classpath.txt>
```

1728 层含 0..1727 共 1728 个模组，实测：3456 个 java 文件、1728 个 jar、
约 8.7 MB、耗时约 30 秒（`--classpath` 可以用 `E:\nomods-neoforge1.21.1\build\massbuild\compile-classpath.txt`
这类已经解析好的文件，省掉 Gradle 解析步骤）。

> 全装 1728 个模组时链顶是奇数级（level 1727 = 修复型），反而不崩；
> 想让它崩，去掉最后一个 jar，让最高级落在偶数级（如 level 1726）即可。

### 生成器参数

- `python generate.py --levels N`：生成 0..N 级（N 也可以很大，如 1727）
- `--prune`：删掉比 N 高的旧级别
- `--list`：打印 0..N 级的名字和类型，不写文件
- `python massbuild.py --levels N --force`：直接构建 0..N 级的 jar 到 `dist\`
- `python massbuild.py --classpath <文件>`：复用已有的 NeoForge 编译 classpath

## 目录结构

```
allthecrash/
├── generate.py          生成器：写出各级模组工程 + settings.gradle
├── massbuild.py         快速构建：javac 一次编译整条链 → dist\*.jar
├── build.ps1            Windows 一键构建（找 JDK 21）
├── build.gradle         根 Gradle 工程（writeCompileClasspath 任务）
├── settings.gradle      generate.py 维护的模块列表
├── gradle.properties    NeoForge / Minecraft / 链版本等共用配置
├── gradle/, gradlew*    Gradle wrapper
├── allthecrash/         level 0 模组工程
├── allthecrashfix/      level 1
├── ...
└── dist/                massbuild.py 产出的 jar
```

## 和 allcrash 的区别

- [allcrash](../allcrash-neoforge1.21.1)：一个模组，服务端下发禁用列表、客户端
  逐项校验，拦住装了指定模组的玩家。
- **allthecrash**：一条自带「修复 / 反修复」的套娃链，崩溃时用浏览器放 Rickroll；
  名字按 `fix`/`crash` 交替并自动 `super` 压缩。

## 注意

- 依赖 NeoForge 21.1.233 / Minecraft 1.21.1（见 `gradle.properties`）。
- 构建机需要 JDK 21 和 Python 3；`massbuild.py` 会自动调用 Gradle 解析一次
  NeoForge 编译 classpath（本机用 `neoforged.forgecdn.net` 镜像，见根 `build.gradle`）。
- 模组只对**客户端**生效（`FMLLoadCompleteEvent` + `Dist.CLIENT` 判断）。
- 再次强调：整活模组，后果自负，别往公开服务器上装。
