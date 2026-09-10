# 产品配图来源与使用范围

## 本次处理
用户要求把首页与实物不匹配的概念配图替换为网上对应产品图片或生成图片。使用内置 image_gen 工具分别生成两张图片，并接入首屏、产品分类卡片及型号预览。原图保留在生成目录，项目使用 assets 内副本。

- [聚丙烯配图](polypropylene-natural-pellets-v1.png)：本色乳白、半透明短柱状颗粒，通用 PP 树脂形态示意。
- [碳纤维配图](carbon-fiber-tow-v1.png)：纸芯上的黑色连续丝束卷筒，通用碳纤维材料形态示意。

这两张均为 AI 生成图片，不是 OECN 样品实拍，不足以证明具体牌号的外观、批次、规格或包装。PP 系列共用类别图，CF 系列共用类别图；所有展示位置及替代文本均说明 AI 示意图属性。暂未核实到 OEGQ800、OEGQ1000 的公开官方实拍，因此不使用其他厂商的产品图冒充它们。

## 网上核对依据
- [聚烯堂 PPH Y40 商品页](https://www.e-juxitang.com/Product/Detail/495f889d63c54b60b3ff0e816961908f)：核对牌号及东华能源宁波厂商信息。未将该页面的价格、库存、照片或承诺引入本地原型。
- [东华能源（宁波）企业标准公开文件](https://static1.tianyancha.com/czd_file/fs/1d9b65c7-ea2a-42ae-a6b4-d2bb061fb08b.pdf)：包含 PPH Y16 / Y26 / Y40 及颗粒外观项目，作为产品形态参考，不构成具体样品外观确认。
- [Toray 官方碳纤维产品资料](https://www.toraycma.com/products/carbon-fiber/)：核对 continuous fiber/tow 类产品形态，明确与编织物及成品复材区分。仅作类别参考，与 OEGQ 系列无同一性证明。
- [Toray 丝束卷筒参考展示](https://www.directindustry.fr/prod/toray-carbon-fiber-composite-materials/product-37814-259629.html)：用于核对卷绕、纸芯及丝束外形；没有下载或复用其照片。

## 最终生成提示词
### PP
Use case: product-mockup. Asset type: production website product-family photograph, square composition. Create a photorealistic studio macro photograph of a modest low mound of virgin natural polypropylene resin pellets, commercially plausible PP fiber-grade feedstock. Actual pellets are tiny 2–4 mm milky-white to translucent unpigmented short cylindrical cut granules, oval-ended cylinders with subtly flattened cut faces, slight variation in shape and soft waxy satin surfaces. Show hundreds of tiny pellets touching in a naturally spilled pile with a few individual pellets around its edges. They must look like industrial polymer feedstock, NOT golden beans, pearls, eggs, rice, rocks, powder or transparent glass crystals. Seamless very dark charcoal green-black matte studio tabletop and backdrop (#111713 family) appropriate for OECN existing black/champagne website; neutral softbox light to preserve neutral white pellet color, subtle shadow. Three-quarter top-down macro angle, realistic optical depth, sharp detail across the main mound. Pile centered slightly above middle, occupying about 62 percent of frame width; top 15 percent and bottom 22 percent uncluttered dark background for website overlays, all product edges visible. Commercially restrained elegant industrial catalog photo, realistic microtexture. No typography, no logos, no branded packaging, no bags, no labels, no measurements, no grid, no orbit rings, no watermark. This is a generic material-family illustration, do not fabricate a specific grade's appearance or certifications.

### CF
Use case: product-mockup. Asset type: production website product-family photograph, square composition, companion asset to a neutral-white polymer pellet photograph on a dark green-black seamless studio tabletop. Create a highly photorealistic catalog photograph of one industrial bobbin of continuous black carbon-fiber tow tightly wound around a simple tan kraft cardboard cylindrical hollow core. The exposed cardboard tube extends a little at each end and its hollow opening is visible in a three-quarter view. The bobbin's finely wound parallel continuous filaments have a dark graphite satin sheen with directional silver-gray highlights; fine dense thin lines follow real winding geometry. A single narrow flat untwisted black tow tail, only a few millimetres wide, leaves the spool and rests in a natural gentle curve on the tabletop, ending in a small amount of fine filament separation. NO woven carbon cloth, no carbon-fiber plate, no finished automotive parts, no checkerboard or twill pattern, no decorative mesh, no metal wire, no giant empty flange discs. Spool rests on its curved side, axis diagonally across frame; composition centered slightly above middle occupying about 60 percent of image width; generous dark clear padding, bottom 22 percent and top 15 percent uncluttered for UI text. Neutral controlled soft studio rim lighting, realistic contact shadows, no warm gold tint on fibers, refined restrained commercial product photography. Background dark charcoal green-black matte (#111713 family). No text, no branding, no labels, no watermark. Generic material-family illustration only, no claim that it depicts an actual OEGQ800 or OEGQ1000 sample.

## 前端呈现
移除金色粒子画布、CSS 编织图和单颗金色模型。CF 首屏保留低幅鼠标视差与悬停放大；分类卡片跟随鼠标微动；型号选择联动对应材料类别图。尊重减少动态效果设置。图片由本地文件加载，不依赖外站热链。

## 可拨动 PP 颗粒初版（2026-09-08，已替换）

新增 `polypropylene-pellet-sprite-v1.png`，内置 image_gen 生成的单颗乳白色短柱状 PP 颗粒，1254 × 1254 RGBA 真透明背景。首屏用 564 个独立实例组成可拨动的颗粒堆，Canvas 渲染、空间哈希碰撞、重力与摩擦近似模拟；停稳后停止重绘。无外部物理库，也不上传鼠标或询价数据。手机轻点可拨动，不阻止页面纵向滚动。

此素材同样是 AI 材料类别示意，不是具体牌号实拍或经过标定的物理仿真。开启减少动态效果或素材加载失败时，回退到原静态 PP 配图；商品卡片保持原配图。

### 单颗粒最终生成提示词

Use case: product-mockup. Asset type: one transparent PNG sprite for a physically interactive pile of polypropylene pellets on a dark premium materials website. Generate exactly ONE natural unpigmented polypropylene pellet, isolated against a genuinely transparent alpha background. No ground plane, no drop shadow, no ambient floor shadow, no text or watermark. Material: milky translucent white polymer, soft waxy satin surface, faint subsurface scattering, realistic subtle texture, NOT metallic, NOT gold, NOT a pearl, NOT glass. Shape: small short cylindrical extruded resin granule approximately 3mm diameter by 3mm length with rounded irregular edges and two slightly flattened cut faces, viewed from an elevated three-quarter angle so the near cut face and curved side are both visible. Orient cylinder axis diagonal top-left to bottom-right. Single complete object centered occupying 72 percent of square image width and height, fully visible with ample transparent padding. Neutral diffuse light from upper left; off-white shaded underside but no dark outline. Product-macro photorealism, industrial PP feedstock, not food. Do not create a collection, sheet, collage or pile. Real transparency is essential for compositing hundreds of copies.

## 真实度修订：实时 3D（当前版本）

用户指出重复贴图不真实后，首屏不再使用单颗粒位图。改用 `pellet-renderer.js` 的 WebGL2 立体短柱网格，共 982 颗，逐颗变化尺寸、朝向、截面、微小挤出不规则度及色调。统一固定光源，深度遮挡与 2048px 阴影图提供接触阴影，柔和高光和近似透光补光表现乳白树脂。物理仍是球形接触的视觉近似，不是经产品参数标定的刚体/光学模拟。

首屏标注“3D material study · not a grade photograph”；CF 及产品卡片保留原 AI 类别图片和标注。减少动态效果或 WebGL 不可用时回退原图片。旧单颗粒 PNG 留存供版本追溯，当前首屏不加载它。无 CDN、网络依赖或新增 npm 包。

## CF 3D 交互初版（已替换）

CF 首屏也已改用本地 `carbon-fiber.js` WebGL2 实时模型：中空纸芯及内壁、连续卷绕的黑色丝束、抗锯齿细线纹理、近似方向性高光与细窄丝束尾端。鼠标改变小幅观察角度，轻点产生阻尼摆动，恢复视角按钮或 R 回正。没有复用其他厂商照片或新增生成图片；这是程序化材料展示，不是经标定的纤维形变或牌号模型。

CF 产品卡片继续使用原 AI 类别图；首屏回退也使用该图，标注随实时模型/静态图片自动切换。所有资源在项目本地，不引入第三方 CDN。

## CF 真实度修订（当前首屏）

根据用户指出模型卡通化的反馈，移除 CF 的程序化圆柱模型，直接复用本目录 `carbon-fiber-tow-v1.png` 高清素材。保留素材自身的丝束层次、纸芯纹理、光泽与接触阴影，不再以均匀条纹模拟纤维。未重新生成或修改原图，也未引入其他厂商照片。

`carbon-fiber.js` 现在只控制轻微视差、1.72 倍细节放大及移动查看窗口，不进行形变、假光照或 3D 旋转。照片风格不等于真实样品：所有 CF 展示继续注明 AI 示意图、非具体牌号实拍。PP 的独立 3D 颗粒交互不变。

## 首屏与商品图分离（最新）

用户要求首屏不要与下方重复。先生成直立卷筒 `carbon-fiber-hero-upright-v2.png` 作为候选；用户随后要求再换一张，当前首屏改用 `carbon-fiber-hero-macro-v3.png`：前景连续丝束近景、后方卷筒，突出纤维细节。下方商品卡片和型号预览仍用横放卷筒 `carbon-fiber-tow-v1.png`。两张新图均由内置 image_gen 生成，完整提示词见 `carbon-fiber-hero-v2-notes.md`、`carbon-fiber-hero-v3-notes.md`；不是具体型号实拍。

用户进一步要求更多丝束：基于 v3 使用内置 image_gen 编辑生成 `carbon-fiber-hero-multi-tow-v4.png`，增加前景分束，保留后方卷筒和摄影风格。**当前首屏使用 v4**，下方仍用 v1。编辑提示词与来源见 `carbon-fiber-hero-v4-notes.md`。旧候选均保留。

用户最新澄清要卷筒本体更粗：基于 v4 编辑生成 `carbon-fiber-hero-thick-roll-v5.png`，增厚卷绕层、使外径更饱满，前景丝束数量和布局基本不变。**当前首屏使用 v5**；下方仍使用 v1。编辑记录见 `carbon-fiber-hero-v5-notes.md`。
