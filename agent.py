# -*- coding: utf-8 -*-
"""
Tongqi Timeline 同期年表 — Agentverse Hosted Agent
===================================================
Ask any year (or event / person) and get China and the wider world
side by side at the same moment, with a one-line contrast note and
the year's position on a logarithmic timeline spanning 300,000 years.

问任意年份（或事件/人物），得到同一时刻中国与世界并排对照，
附一句点评和它在 30 万年对数时间轴上的位置。

Architecture / 架构
-------------------
1. Intent parsing (regex + keyword dictionary, pure stdlib)
2. Embedded node database (35 events) + period tables (China / World)
3. Alignment engine: period lookup, nearest node, log-scale position
4. Optional LLM polish: if ASI1_API_KEY is present in the environment
   (Agentverse hosted agents get ASI1_API_KEY / ASI1_BASE_URL injected,
   per Fetch.ai docs), one grounded extra comment line is generated.
   Core facts always come from the embedded database; any LLM failure
   silently falls back to the embedded comment.
5. Agent Chat Protocol layer (uagents) — only active when uagents is
   importable, so the logic above can be unit-tested locally without it.

Deploy: paste this whole file into the Agentverse Build editor and Start.
No agent.run() — hosted mode is managed by the platform.
"""

import math
import os
import re
from datetime import datetime, timezone

# ----------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------
# TODO(待替换): 年表公开链接尚未定。拿到公开链接后只改这一行。
# TODO(replace): public timeline URL not final yet; change this one line.
TIMELINE_URL = "https://muse.ai/s/tong-qi-zhong-xi-dui-zhao-nian-biao-xed79bjxsxdxyxfxa/CNoBbRVWZVvWV6-uaWVh5zwYGrik8kIX7YBJZilVbRc"

NOW_YEAR = 2026
MIN_YEAR = -300000
MAX_YEAR = 2026

# ----------------------------------------------------------------------
# Period tables 时段表 — any year lands in a China period + a World period
# (s=start, e=end exclusive, n=name, d=description, t=contrast note)
# 口径与年表原型一致（~/workspace 年表 app 已审计数据），年份多为约数。
# ----------------------------------------------------------------------
CN_PERIODS = [
    {"s": -300000, "e": -12000, "n": "旧石器时代", "n_en": "Paleolithic",
     "d": "以采集、狩猎为生，小群体协作觅食、分享食物。打制石器与用火，是人与其它动物拉开距离的两件事。",
     "d_en": "Foraging and hunting in small cooperative groups; knapped stone tools and fire set humans apart.",
     "t": "北京人、山顶洞人都在这一段。所谓「石器时代」是保存偏差：木、骨工具早已朽烂，只剩石头留下来。"},
    {"s": -12000, "e": -7000, "n": "新石器曙光", "n_en": "Early Neolithic",
     "d": "冰期结束，气候转暖。人们开始定居、磨制石器、烧制陶器，驯化在各地陆续起步。",
     "d_en": "Post-glacial warming; settlement, polished tools, pottery and early domestication begin.",
     "t": "上山、裴李岗等遗址出现早期陶器与粟作迹象，中国是独立起源的农业中心之一。"},
    {"s": -7000, "e": -5000, "n": "仰韶文化早期", "n_en": "Early Yangshao culture",
     "d": "黄河中游的村落社会种粟、养猪，半坡、姜寨已有规划聚落与公共墓地，社会大体平等。",
     "d_en": "Millet-farming villages on the middle Yellow River; planned settlements, broadly egalitarian.",
     "t": "同期两河的村落也在走同一条路：先有剩余，才谈得上后面的文字与国家。"},
    {"s": -5000, "e": -3300, "n": "仰韶晚期 · 大汶口", "n_en": "Late Yangshao / Dawenkou",
     "d": "人口增长，聚落分化，贫富差距与大型仪式建筑开始出现，社会复杂化加速。",
     "d_en": "Growing population, social differentiation and large ritual structures appear.",
     "t": "还没有文字，但陶器上的刻划符号已经零星出现——是符号，还不是文字系统。"},
    {"s": -3300, "e": -2300, "n": "良渚文化", "n_en": "Liangzhu culture",
     "d": "长江下游出现良渚古城：水利大坝、宫殿区、玉琮玉璧的礼制系统，是东亚最早的区域性文明形态之一。",
     "d_en": "Liangzhu city with dams, palace zone and a jade ritual system — an early regional civilisation.",
     "t": "良渚的玉器礼制与城市规模不输同期任何文明，只是它没留下可释读的文字系统。"},
    {"s": -2300, "e": -1800, "n": "龙山文化", "n_en": "Longshan culture",
     "d": "黄河中下游城址林立，黑陶精致，战争与等级分化加剧，中原向早期国家过渡。",
     "d_en": "Walled towns, fine black pottery, warfare and hierarchy; transition toward early states.",
     "t": "传说中的尧舜禹时代大致对应这一段，考古与传说开始勉强对表。"},
    {"s": -1800, "e": -1600, "n": "二里头文化（夏）", "n_en": "Erlitou culture (Xia)",
     "d": "二里头出现大型宫殿基址、青铜礼器作坊与网格状都邑，被普遍视为夏代中晚期都城所在。",
     "d_en": "Palace foundations, bronze workshops and a planned capital, widely seen as late Xia.",
     "t": "关键对照点：此时二里头尚无成熟文字出土，而两河的书写传统已经用了一千多年。"},
    {"s": -1600, "e": -1046, "n": "商朝", "n_en": "Shang dynasty",
     "d": "青铜文明鼎盛，王权与神权合一。晚商已有成熟的甲骨文——目前可释读的最早汉字系统。",
     "d_en": "Bronze-age kingdom; late Shang oracle-bone script is the earliest readable Chinese writing.",
     "t": "甲骨文出现时，两河已经历了苏美尔、阿卡德、乌尔、古巴比伦四轮王朝更替。"},
    {"s": -1046, "e": -771, "n": "西周", "n_en": "Western Zhou",
     "d": "牧野之战后周人代商，分封制与宗法制成型，礼乐文明奠基，「天命」观念出现。",
     "d_en": "Zhou replaces Shang; enfeoffment, clan law and the Mandate of Heaven take shape.",
     "t": "周公制礼作乐的故事背后，是一次把征服转化为秩序的制度设计。"},
    {"s": -771, "e": -476, "n": "春秋", "n_en": "Spring and Autumn period",
     "d": "周王室东迁，王权衰落，诸侯争霸。孔子（前551–前479）生于这一段的末尾。",
     "d_en": "Zhou authority fades, states contend; Confucius (551–479 BC) lives at its end.",
     "t": "孔子与波斯帝国、释迦牟尼、毕达哥拉斯大致同时——轴心时代的东西方在同一页上。"},
    {"s": -475, "e": -221, "n": "战国", "n_en": "Warring States period",
     "d": "七雄兼并，变法与百家争鸣并进，铁器、郡县、成文法全面铺开。",
     "d_en": "Seven states, reforms and the Hundred Schools; iron, counties and written law spread.",
     "t": "当秦在西方崛起时，地中海世界刚经历亚历山大东征，进入希腊化时代。"},
    {"s": -221, "e": -207, "n": "秦朝", "n_en": "Qin dynasty",
     "d": "秦始皇统一六国，书同文、车同轨、统一度量衡与货币，郡县制推行全国。",
     "d_en": "First Emperor unifies China: one script, one gauge, one currency, commanderies nationwide.",
     "t": "统一比罗马的统一早了约两个世纪，但秦祚极短，制度却被汉朝接住。"},
    {"s": -202, "e": 220, "n": "汉朝", "n_en": "Han dynasty",
     "d": "四百年大一统王朝成型：儒术定于一尊，丝绸之路开通，造纸术改进，史书体例确立。",
     "d_en": "Four centuries of empire: Confucian orthodoxy, Silk Road, improved papermaking.",
     "t": "汉与罗马隔着整个欧亚大陆遥遥相对，是当时世界上两个最大的帝国。"},
    {"s": 220, "e": 589, "n": "魏晋南北朝", "n_en": "Wei, Jin and Northern–Southern dynasties",
     "d": "分裂与民族交融并行，佛教大规模传入，门阀政治与山水田园文化同时生长。",
     "d_en": "Division and ethnic fusion; Buddhism spreads widely.",
     "t": "北方草原民族南下与南方开发，为隋唐的大统一重新攒人。"},
    {"s": 589, "e": 907, "n": "隋唐", "n_en": "Sui and Tang dynasties",
     "d": "重新统一后科举、均田、大运河成型；唐朝是开放的世界性帝国，长安是国际都市。",
     "d_en": "Reunification, examinations, Grand Canal; Tang Chang'an is a cosmopolitan capital.",
     "t": "唐立国时，伊斯兰教已在阿拉伯半岛传播近十年，欧洲尚在中世纪早期。"},
    {"s": 907, "e": 1279, "n": "五代宋辽金", "n_en": "Five Dynasties, Song, Liao and Jin",
     "d": "经济重心南移完成，活字印刷、火药、指南针进入实用，市民文化与理学兴起。",
     "d_en": "Economic centre moves south; printing, gunpowder and compass in practical use.",
     "t": "宋代的城市与商业繁荣，在当时的世界里相当靠前。"},
    {"s": 1279, "e": 1368, "n": "元朝", "n_en": "Yuan dynasty",
     "d": "蒙古帝国打通欧亚大陆，驿站与海运让东西方人员、物产、技术加速流动。",
     "d_en": "Mongol empire links Eurasia; relay stations and sea routes speed exchange.",
     "t": "马可·波罗的中国见闻在这一段传回欧洲。"},
    {"s": 1368, "e": 1644, "n": "明朝", "n_en": "Ming dynasty",
     "d": "郑和下西洋在前半段，后半段海禁与内敛并行；白银大量流入，商品经济活跃。",
     "d_en": "Zheng He's voyages early on, maritime bans later; silver inflows and commercial growth.",
     "t": "明立国后不久，欧洲开始文艺复兴的扩散与大航海的筹备。"},
    {"s": 1644, "e": 1912, "n": "清朝", "n_en": "Qing dynasty",
     "d": "疆域奠定近代中国的版图；19世纪起在工业化的世界面前被动卷入全球体系。",
     "d_en": "Territory shapes modern China's map; from the 1800s drawn into the industrial world system.",
     "t": "乾隆时期中国GDP总量仍居世界前列，但工业革命的曲线已经在英国拐弯。"},
    {"s": 1912, "e": 1949, "n": "民国", "n_en": "Republic of China",
     "d": "帝制结束，共和、军阀、抗战与新文化运动交织，现代国家转型艰难推进。",
     "d_en": "Empire ends; republic, warlords, war against Japan and cultural revolution intertwine.",
     "t": "这37年里世界打了两场世界大战，冷战格局开始成形。"},
    {"s": 1949, "e": 2027, "n": "现代中国", "n_en": "Modern China",
     "d": "从工业化追赶到成为世界第二大经济体，互联网与人工智能时代全面参与全球竞争。",
     "d_en": "From industrial catch-up to the world's second-largest economy, now competing in AI.",
     "t": "指数增长的末端，中西又一次站在同一条曲线上竞争——这一次差距以年计，不以千年计。"},
]

WD_PERIODS = [
    {"s": -300000, "e": -12000, "n": "旧石器时代 · 智人扩散", "n_en": "Paleolithic · Homo sapiens disperses",
     "d": "智人在非洲出现并扩散到全球：约6.5万年前沿南部海岸抵达澳大利亚——比进入东亚内陆还早，且必须跨海，说明当时已有渡海能力。",
     "d_en": "Sapiens emerges in Africa and spreads worldwide, reaching Australia by sea ~65,000 years ago.",
     "t": "扩散不是一支队伍走遍天下，而是气候、地理与偶然共同作用的多线进程。"},
    {"s": -12000, "e": -8000, "n": "农业革命（新月沃土）", "n_en": "Agricultural revolution (Fertile Crescent)",
     "d": "两河流域北缘的新月沃土率先驯化小麦、大麦，山羊、绵羊随后被驯养；定居村落如杰里科出现。",
     "d_en": "Wheat, barley, goats and sheep first domesticated in the Fertile Crescent; Jericho settled.",
     "t": "斯塔夫里阿诺斯的提醒：农业不是天堂的门票——采集生活本更舒适，是人口压力把人推向了种地。"},
    {"s": -8000, "e": -5500, "n": "新石器村落扩散", "n_en": "Neolithic villages spread",
     "d": "农业向安纳托利亚、埃及、伊朗高原扩散，恰塔霍裕克等大型聚落出现，陶器与纺织普及。",
     "d_en": "Farming spreads to Anatolia, Egypt and Iran; large settlements like Çatalhöyük appear.",
     "t": "食物生产者取代食物采集者，是《全球通史》前两章的主线。"},
    {"s": -5500, "e": -3100, "n": "苏美尔与埃及前王朝", "n_en": "Sumer and predynastic Egypt",
     "d": "两河下游灌溉农业养出城市，神庙成为经济中心；为管理剩余物资，记账的需求催生了文字的前身。",
     "d_en": "Irrigation cities grow in lower Mesopotamia; accounting for surplus births proto-writing.",
     "t": "文字不是诗人发明的，是会计发明的——先有剩余和管理，才有书写。"},
    {"s": -3100, "e": -2334, "n": "苏美尔城邦 + 埃及古王国", "n_en": "Sumerian city-states + Egyptian Old Kingdom",
     "d": "苏美尔城邦林立，楔形文字成熟，学校培养书吏；埃及实现统一，金字塔时代开启（胡夫金字塔约前2560年）。",
     "d_en": "Sumerian city-states and mature cuneiform; Egypt unified, pyramid age begins.",
     "t": "两条大河，两种脾气：两河泛滥无常，尼罗河涨落可测——宗教与王权的性格差异由此而来。"},
    {"s": -2334, "e": -2154, "n": "阿卡德帝国", "n_en": "Akkadian Empire",
     "d": "萨尔贡征服苏美尔城邦，建立第一个统治两河流域的帝国，中央集权的雏形出现。",
     "d_en": "Sargon conquers Sumer and founds the first empire ruling Mesopotamia.",
     "t": "帝国比城邦晚了一千多年才出现：统一从来不是文明的默认状态。"},
    {"s": -2154, "e": -2004, "n": "乌尔第三王朝（新苏美尔）", "n_en": "Ur III (Neo-Sumerian)",
     "d": "乌尔纳姆创立王朝，其子舒尔吉完成改革；《乌尔纳姆法典》是目前已知最早的成文法典。",
     "d_en": "Ur-Nammu founds the dynasty, his son Shulgi reforms it; earliest known law code.",
     "t": "苏美尔语此后口语消亡，却作为学术与宗教语言被书写了近两千年，如同欧洲的拉丁语。"},
    {"s": -2004, "e": -1595, "n": "古巴比伦王朝", "n_en": "Old Babylonian kingdom",
     "d": "汉谟拉比（约前1792–前1750年在位）统一两河，其法典刻石立于神庙——不是最早的法典，却是最完整、最著名的一部。",
     "d_en": "Hammurabi unifies Mesopotamia; his stele is the most complete early law code.",
     "t": "约前1595年赫梯人攻陷巴比伦——距汉谟拉比去世约150年。赫梯打完即撤，留下权力真空。"},
    {"s": -1595, "e": -1155, "n": "加喜特巴比伦 · 埃及新王国 · 赫梯", "n_en": "Kassite Babylon · New Kingdom Egypt · Hittites",
     "d": "加喜特人统治巴比伦约440年，全盘巴比伦化，并与埃及法老互通信件联姻（阿马尔那书信）。同期埃及新王国与赫梯争霸叙利亚。",
     "d_en": "Kassites rule Babylon ~440 years; New Kingdom Egypt and Hittites contend for Syria.",
     "t": "最长命的王朝最没有存在感：稳定不产生故事，但四百年的稳定本身就是成就。"},
    {"s": -1155, "e": -911, "n": "青铜崩溃后的动荡期", "n_en": "Aftermath of the Bronze Age collapse",
     "d": "埃兰灭加喜特，海上民族冲击东地中海，埃及与赫梯相继衰落，北方的亚述在积蓄力量。",
     "d_en": "Sea Peoples, fallen empires, Assyria gathering strength in the north.",
     "t": "这一段史料稀少、王朝短促——混乱的时代留给后人的记录也最少，又是保存偏差。"},
    {"s": -911, "e": -612, "n": "新亚述帝国", "n_en": "Neo-Assyrian Empire",
     "d": "亚述把战争做成系统工程：常备军、铁制武器、攻城器械与大规模强制迁徙。亚述巴尼拔在尼尼微建起古代世界最大的图书馆。",
     "d_en": "War as a system: standing army, iron weapons, deportations; Ashurbanipal's great library.",
     "t": "我们今天能读《吉尔伽美什史诗》，靠的正是这座图书馆的泥板。"},
    {"s": -612, "e": -539, "n": "新巴比伦（迦勒底）", "n_en": "Neo-Babylonian (Chaldean) kingdom",
     "d": "尼布甲尼撒二世重建巴比伦；迦勒底祭司的天文记录精密系统化，黄道十二宫体系成形。",
     "d_en": "Nebuchadnezzar II rebuilds Babylon; Chaldean astronomy systematises the zodiac.",
     "t": "新巴比伦只有约90年，却留下了影响至今的星座体系——时长与影响力从不成正比。"},
    {"s": -539, "e": -330, "n": "波斯帝国", "n_en": "Persian Empire",
     "d": "居鲁士攻入巴比伦，两河独立文明史终结。波斯以行省制与宽容政策统治从印度河到爱琴海的帝国。",
     "d_en": "Cyrus takes Babylon; Persia rules from the Indus to the Aegean by satrapies and tolerance.",
     "t": "孔子、释迦牟尼、毕达哥拉斯都在这一段活动——轴心时代是全球同步的。"},
    {"s": -330, "e": -30, "n": "希腊化时代", "n_en": "Hellenistic age",
     "d": "亚历山大东征后希腊文化与东方传统融合，亚历山大港成为学术中心。",
     "d_en": "After Alexander, Greek and Eastern traditions fuse; Alexandria becomes a scholarly hub.",
     "t": "马拉松战役（前490年）在这一段之前：希腊城邦先挡住波斯，才有后来的古典黄金时代。"},
    {"s": -30, "e": 476, "n": "罗马帝国", "n_en": "Roman Empire",
     "d": "罗马统一地中海世界，法律、道路与城市体系覆盖欧亚西端；帝国后期基督教成为国教。",
     "d_en": "Rome unifies the Mediterranean; law, roads and cities span the western end of Eurasia.",
     "t": "罗马与汉朝是欧亚大陆两端的双子帝国，彼此知道对方存在，却从未正式相遇。"},
    {"s": 476, "e": 1453, "n": "中世纪", "n_en": "Middle Ages",
     "d": "西欧封建化，拜占庭守住东罗马千年，伊斯兰文明在科学、医学、数学上领跑。",
     "d_en": "Feudal western Europe, Byzantium endures, Islamic civilisation leads in science.",
     "t": "「黑暗时代」只适用于西欧一隅——同一时期的巴格达与长安灯火通明。"},
    {"s": 1453, "e": 1760, "n": "大航海 · 文艺复兴 · 科学革命", "n_en": "Age of exploration, Renaissance, Scientific Revolution",
     "d": "君士坦丁堡陷落，哥伦布抵达美洲，印刷术扩散，哥白尼到牛顿完成科学革命，全球贸易网络成形。",
     "d_en": "Constantinople falls, Columbus reaches the Americas, print spreads, science is revolutionised.",
     "t": "美洲白银经马尼拉流入明清中国——全球化在这一段已经开始咬合。"},
    {"s": 1760, "e": 1914, "n": "工业革命", "n_en": "Industrial Revolution",
     "d": "蒸汽机、工厂制、铁路与电报重构生产与社会，欧洲列强把工业优势转化为全球殖民扩张。",
     "d_en": "Steam, factories, railways and telegraph remake production; industrial power becomes empire.",
     "t": "人类发展曲线在这一段陡然拐弯：此前几千年的变化速度，被此后一百多年超过。"},
    {"s": 1914, "e": 1945, "n": "两次世界大战", "n_en": "Two world wars",
     "d": "总体战、经济大萧条与意识形态对决重塑世界秩序，核武器在末尾登场。",
     "d_en": "Total war, depression and ideology remake the order; nuclear weapons arrive at the end.",
     "t": "技术指数增长的同时，毁灭能力也在指数增长——敬畏与约束的问题从此无法回避。"},
    {"s": 1945, "e": 1991, "n": "冷战", "n_en": "Cold War",
     "d": "美苏对峙、去殖民化、登月与半导体革命并行，全球化在两大阵营之间艰难展开。",
     "d_en": "US–Soviet standoff, decolonisation, Moon landing and the semiconductor revolution.",
     "t": ""},
    {"s": 1991, "e": 2027, "n": "全球化与智能时代", "n_en": "Globalisation and the intelligence age",
     "d": "互联网、移动计算与人工智能接连爆发，算力与模型能力呈指数曲线上升。",
     "d_en": "Internet, mobile computing and AI erupt in sequence; capability curves go exponential.",
     "t": "从石器到AI：前29万年磨一把手斧，最近200年走完剩下的几乎全部路程。"},
]

# ----------------------------------------------------------------------
# Event nodes 事件节点 (y=year, negative=BC; t=title; cn/wd sides; x=contrast)
# 前 27 个与年表原型一致；其后 8 个为补齐覆盖（印度河/埃及新王国/宋/明/清/
# 1840/1912/1949），年份为通行约数。
# ----------------------------------------------------------------------
EVENTS = [
    {"y": -300000, "t": "智人出现", "t_en": "Homo sapiens appears",
     "cn": "旧石器时代的人们", "cnD": "非洲出现早期智人；中国大地上活动的是直立人与早期人类。",
     "wd": "智人在非洲出现", "wdD": "摩洛哥杰贝尔依罗等地出土约30万年前的智人化石。",
     "cn_en": "Early humans in China", "wd_en": "Early Homo sapiens in Africa",
     "x": "同一物种，两个起点：此后十几万年，人类才陆续走遍各大洲。",
     "x_en": "One species, two starting points; humans take another 100,000+ years to fill the continents."},
    {"y": -32000, "t": "洞穴艺术与象征行为", "t_en": "Cave art and symbolic behaviour",
     "cn": "山顶洞人（约距今3.4万年）", "cnD": "北京周口店山顶洞人会埋葬死者、用骨针缝制，穿孔兽牙等装饰品出现——年代为约数。",
     "wd": "洞穴壁画繁荣 · 已抵达澳大利亚", "wdD": "欧洲出现肖维等洞穴壁画；人类早在约6.5万年前已跨海抵达澳大利亚。",
     "cn_en": "Upper Cave people near Beijing", "wd_en": "Cave painting flourishes; Australia already reached",
     "x": "抵达澳大利亚要跨过开阔海面——没有留下船，渡海能力本身就是证据。",
     "x_en": "Reaching Australia meant crossing open sea — no boat survives, but the crossing itself is the evidence."},
    {"y": -10000, "t": "农业革命起步", "t_en": "Agriculture begins",
     "cn": "新石器曙光", "cnD": "中国境内开始出现定居与早期驯化的迹象，粟与稻的驯化各自起步。",
     "wd": "新月沃土驯化小麦大麦", "wdD": "两河新月沃土率先驯化小麦、大麦、山羊——从食物采集者转向食物生产者。",
     "cn_en": "Early Neolithic in China", "wd_en": "Wheat and barley domesticated in the Fertile Crescent",
     "x": "农业在全球至少独立起源了七八次：中国与两河是其中最早的两处，互不知晓。",
     "x_en": "Farming was invented independently at least seven times; China and Mesopotamia were two of the earliest, unaware of each other."},
    {"y": -7000, "t": "最早的村落社会", "t_en": "Earliest village societies",
     "cn": "裴李岗 · 磁山", "cnD": "黄河中游出现种粟、养猪、制陶的定居村落。",
     "wd": "杰里科古城", "wdD": "约旦河谷的杰里科已有石墙与塔楼，是持续定居的最早城镇之一。",
     "cn_en": "Peiligang and Cishan villages", "wd_en": "Jericho, an early walled town",
     "x": "两边都在同一件事上起步：把食物存下来，把人留下来。",
     "x_en": "Both sides start on the same project: store food, and people stay."},
    {"y": -5000, "t": "仰韶鼎盛", "t_en": "Yangshao at its height",
     "cn": "半坡 · 姜寨聚落", "cnD": "仰韶村落有壕沟、公共墓地与中心广场，社会大体平等。",
     "wd": "苏美尔南部的灌溉村落", "wdD": "乌拜德文化的村落沿河分布，神庙开始成为聚落中心。",
     "cn_en": "Banpo and Jiangzhai settlements", "wd_en": "Irrigation villages of southern Sumer",
     "x": "此时两边都还没有文字、没有国家——文明的零件正在各地分别攒齐。",
     "x_en": "Neither side has writing or a state yet — the parts of civilisation are being assembled separately."},
    {"y": -3300, "t": "文字诞生", "t_en": "Writing is born",
     "cn": "良渚古城兴建", "cnD": "良渚筑城、修水利大坝、制玉礼器，区域文明成形，但未见成熟文字系统。",
     "wd": "楔形文字在乌鲁克出现", "wdD": "苏美尔人为记账在泥板上压出楔形符号——已知最早的文字系统之一。",
     "cn_en": "Liangzhu city under construction", "wd_en": "Cuneiform appears at Uruk",
     "x": "同一年代：一边把权力刻在玉上，一边把账目刻在泥上。哪种算「文明」，取决于你定的标准。",
     "x_en": "Same era: one side carves power into jade, the other carves accounts into clay."},
    {"y": -3100, "t": "埃及统一", "t_en": "Egypt unified",
     "cn": "龙山文化早期", "cnD": "中原与海岱地区城址渐起，社会分化加剧。",
     "wd": "纳尔迈统一上下埃及", "wdD": "法老政权成形，象形文字系统化，王朝史开启。",
     "cn_en": "Early Longshan culture", "wd_en": "Narmer unifies Upper and Lower Egypt",
     "x": "埃及比中国早约一千年出现统一王权——大河的脾气不同，国家的出场顺序也不同。",
     "x_en": "Egypt gets unified kingship ~1,000 years before China — different rivers, different order of arrival."},
    {"y": -2600, "t": "印度河文明鼎盛", "t_en": "Indus Valley civilisation at its height",
     "cn": "良渚晚期 · 龙山兴起", "cnD": "良渚走向衰落，龙山文化在黄河中下游扩散。",
     "wd": "摩亨佐-达罗与哈拉帕", "wdD": "印度河城市有网格街道、排水系统与标准化度量衡，印章文字至今未释读。",
     "cn_en": "Late Liangzhu, Longshan rising", "wd_en": "Mohenjo-daro and Harappa",
     "x": "印度河文明城市规划极佳却留下未释读的文字——我们知道它先进，却听不见它说话，又是保存与证据的问题。",
     "x_en": "Superb city planning, undeciphered script: we know it was advanced, but cannot hear it speak."},
    {"y": -2560, "t": "胡夫金字塔", "t_en": "Great Pyramid of Khufu",
     "cn": "良渚晚期 · 龙山兴起", "cnD": "良渚走向衰落，龙山文化在黄河中下游扩散，黑陶与城址增多。",
     "wd": "胡夫金字塔落成", "wdD": "约230万块石料、146米高，是此后三千多年里人类最高的建筑。",
     "cn_en": "Late Liangzhu, Longshan rising", "wd_en": "Great Pyramid completed",
     "x": "胡夫的石塔立起来时，中国还没有可与之相比的纪念性建筑——但良渚的水坝工程同样需要组织上万人。",
     "x_en": "No Chinese monument rivals the pyramid yet — but Liangzhu's dams also mobilised tens of thousands."},
    {"y": -2334, "t": "萨尔贡建帝国", "t_en": "Sargon founds an empire",
     "cn": "龙山文化晚期", "cnD": "中原城址林立、战争频繁，向早期国家过渡。",
     "wd": "萨尔贡建立阿卡德帝国", "wdD": "人类历史上第一个帝国：征服苏美尔城邦，统治两河。",
     "cn_en": "Late Longshan culture", "wd_en": "Sargon founds the Akkadian Empire",
     "x": "世界出现第一个帝国时，中国还在城邦林立的阶段——这个阶段中国要再走一千多年。",
     "x_en": "The world's first empire appears while China is still a landscape of towns — for another millennium."},
    {"y": -2100, "t": "最早的成文法典", "t_en": "Earliest written law code",
     "cn": "二里头前夜", "cnD": "中原龙山晚期向二里头过渡，早期国家呼之欲出。",
     "wd": "《乌尔纳姆法典》颁布", "wdD": "乌尔纳姆立法，比汉谟拉比法典早约350年，是已知最早的成文法典。",
     "cn_en": "On the eve of Erlitou", "wd_en": "Code of Ur-Nammu issued",
     "x": "注意纠正：乌尔纳姆的儿子是舒尔吉。汉谟拉比是三百多年后的人，两个王朝别接错线。",
     "x_en": "Ur-Nammu's son was Shulgi; Hammurabi came 350 years later — don't splice the dynasties."},
    {"y": -1754, "t": "汉谟拉比法典", "t_en": "Code of Hammurabi",
     "cn": "二里头文化（夏代中晚期）", "cnD": "宫殿、青铜作坊、都邑格局俱全，但尚无成熟文字出土。",
     "wd": "《汉谟拉比法典》刻石颁布", "wdD": "古巴比伦王汉谟拉比的法典是最完整的一部古代法典，契约社会在此成型。",
     "cn_en": "Erlitou culture (mid-late Xia)", "wd_en": "Hammurabi's Code carved in stone",
     "x": "最经典的一幕对照：巴比伦把282条法律刻上玄武岩时，二里头的工匠正在铸青铜——一边靠文字治国，一边靠礼器治国。",
     "x_en": "Babylon carves 282 laws in basalt while Erlitou casts bronze — rule by writing vs rule by ritual vessels."},
    {"y": -1595, "t": "赫梯攻陷巴比伦", "t_en": "Hittites sack Babylon",
     "cn": "商朝建立前后", "cnD": "约前1600年商汤建国，二里岗文化扩张，青铜与城邑再上台阶。",
     "wd": "赫梯大军攻陷巴比伦城", "wdD": "距汉谟拉比去世约150年。赫梯攻城后撤走，加喜特人随后填补真空。",
     "cn_en": "Shang dynasty founded around now", "wd_en": "Hittite army sacks Babylon",
     "x": "赫梯「垄断冶铁」的说法被夸大了：他们较早用铁，真正把铁器武装成体系的是后来的亚述。",
     "x_en": "The Hittite 'iron monopoly' is exaggerated; Assyria later weaponised iron at scale."},
    {"y": -1274, "t": "卡迭石战役", "t_en": "Battle of Kadesh",
     "cn": "商朝晚期 · 妇好时代", "cnD": "武丁中兴，妇好领兵征战，甲骨文记录的战争与祭祀成系统。",
     "wd": "拉美西斯二世战赫梯", "wdD": "埃及新王国与赫梯在卡迭石大战，战后签订已知最早的成文和约之一。",
     "cn_en": "Late Shang, age of Fu Hao", "wd_en": "Ramesses II vs the Hittites at Kadesh",
     "x": "同一代人：商王的王后在黄河边领兵，法老在叙利亚与赫梯签和约——两个青铜世界互不知晓。",
     "x_en": "A Shang queen leads armies on the Yellow River while Pharaoh signs a treaty in Syria — two bronze worlds, unaware of each other."},
    {"y": -1250, "t": "甲骨文成熟", "t_en": "Oracle-bone script matures",
     "cn": "殷墟甲骨文", "cnD": "商王占卜刻辞成系统，汉字有了可释读的最早成熟形态。",
     "wd": "加喜特巴比伦 · 埃及新王国晚期", "wdD": "加喜特王朝统治巴比伦已三百多年；拉美西斯二世时代的埃及仍在与赫梯争霸。",
     "cn_en": "Oracle bones at Yinxu", "wd_en": "Kassite Babylon, late New Kingdom Egypt",
     "x": "甲骨文登场时，楔形文字已经用了两千年。晚起步两千年——但汉字是唯一连续使用至今的古文字。",
     "x_en": "Oracle script arrives 2,000 years after cuneiform — yet Chinese characters are the only ancient script still in continuous use."},
    {"y": -1046, "t": "牧野之战", "t_en": "Battle of Muye",
     "cn": "周灭商，西周建立", "cnD": "武王克商，分封宗法成型，中国政治秩序第一次大规模制度化。",
     "wd": "青铜崩溃后的重组期", "wdD": "青铜时代崩溃（约前1200年）已过去约150年，埃及进入第三中间期，亚述尚未崛起。",
     "cn_en": "Zhou overthrows Shang", "wd_en": "Reorganisation after the Bronze Age collapse",
     "x": "中国完成第一次王朝更替的制度化时，地中海正处在崩溃后的漫长重组期。",
     "x_en": "China institutionalises dynastic change while the Mediterranean is still reorganising after collapse."},
    {"y": -911, "t": "新亚述帝国", "t_en": "Neo-Assyrian Empire",
     "cn": "西周晚期", "cnD": "周王室权威开始松动，诸侯势力坐大。",
     "wd": "新亚述帝国扩张开始", "wdD": "亚述以常备军、铁器与迁徙政策横扫近东，最终统一包括埃及在内的广大地区。",
     "cn_en": "Late Western Zhou", "wd_en": "Neo-Assyrian expansion begins",
     "x": "亚述巴尼拔的图书馆藏了两万多块泥板——征服者同时是最认真的文献保存者。",
     "x_en": "Ashurbanipal's library held 20,000+ tablets — the conqueror was also the most serious archivist."},
    {"y": -626, "t": "新巴比伦兴起", "t_en": "Neo-Babylonian kingdom rises",
     "cn": "春秋中期", "cnD": "齐桓、晋文之后争霸继续，华夏世界在分裂中整合。",
     "wd": "迦勒底人建立新巴比伦", "wdD": "那波帕拉萨尔联合米底灭亚述，尼布甲尼撒二世随后重建巴比伦。",
     "cn_en": "Mid Spring-and-Autumn China", "wd_en": "Chaldeans found Neo-Babylon",
     "x": "新巴比伦只活了87年，却留下黄道十二宫——有些王朝靠长度留名，有些靠一件作品。",
     "x_en": "Neo-Babylon lived only 87 years but left the zodiac — some dynasties are remembered for one work."},
    {"y": -551, "t": "孔子出生", "t_en": "Confucius is born",
     "cn": "孔子生于鲁国", "cnD": "前551年孔子出生，春秋末期的思想爆发开始酝酿。",
     "wd": "波斯帝国全盛 · 释迦牟尼时代", "wdD": "居鲁士已建波斯帝国；释迦牟尼在印度活动，毕达哥拉斯在希腊讲学。",
     "cn_en": "Confucius born in Lu", "wd_en": "Persian Empire ascendant; age of the Buddha",
     "x": "轴心时代：孔子、佛陀、毕达哥拉斯在同一代人里各自发问——这是全表最值得停留的一页。",
     "x_en": "Axial Age: Confucius, the Buddha and Pythagoras ask their questions in the same generation."},
    {"y": -490, "t": "马拉松战役", "t_en": "Battle of Marathon",
     "cn": "春秋末 · 吴越争霸", "cnD": "吴越争霸正酣，孙子、伍子胥、范蠡都在这一幕里。",
     "wd": "马拉松战役", "wdD": "雅典以少胜多击败波斯，传令兵奔回雅典报捷的传说由此而来。",
     "cn_en": "Wu–Yue rivalry in late Spring-and-Autumn", "wd_en": "Athens defeats Persia at Marathon",
     "x": "前490年，中国这边是夫差与勾践的时代。",
     "x_en": "In 490 BC, China is in the age of Fuchai and Goujian."},
    {"y": -221, "t": "秦统一", "t_en": "Qin unifies China",
     "cn": "秦始皇统一六国", "cnD": "书同文、车同轨、郡县制——中国进入大一统时代。",
     "wd": "罗马崛起 · 希腊化世界", "wdD": "亚历山大帝国已碎为希腊化诸国，罗马正在意大利半岛上扩张。",
     "cn_en": "First Emperor unifies the six states", "wd_en": "Rome rising in a Hellenistic world",
     "x": "秦统一后208年，罗马才完成对地中海的统一；但秦只有15年，罗马的制度跑了几百年。",
     "x_en": "Rome completes Mediterranean unification 208 years later; Qin lasted 15 years, Roman institutions ran for centuries."},
    {"y": 105, "t": "造纸术改进", "t_en": "Papermaking improved",
     "cn": "蔡伦改进造纸", "cnD": "东汉蔡伦系统改进造纸工艺，知识传播的成本开始下降。",
     "wd": "罗马帝国 · 图拉真时代", "wdD": "罗马疆域即将达到极盛，安敦尼王朝的黄金时代在前方。",
     "cn_en": "Cai Lun improves papermaking", "wd_en": "Roman Empire under Trajan",
     "x": "纸在这一年还只是中国的内部事务；再过一千年，它会改写整个欧亚大陆。",
     "x_en": "Paper is still a Chinese domestic affair; a millennium later it rewrites Eurasia."},
    {"y": 618, "t": "唐朝建立", "t_en": "Tang dynasty founded",
     "cn": "唐立国", "cnD": "隋亡唐兴，贞观之治在即，长安将成为世界都市。",
     "wd": "伊斯兰教兴起之初", "wdD": "穆罕默德已在麦加传教数年，622年将迁往麦地那（希吉拉）；拜占庭与波斯萨珊两败俱伤。",
     "cn_en": "Tang founded as Sui falls", "wd_en": "Islam in its first years",
     "x": "唐开国时，旧大陆的西端正在为下一轮大洗牌腾地方。",
     "x_en": "As Tang opens, the western end of the Old World is clearing space for the next reshuffle."},
    {"y": 960, "t": "宋朝建立", "t_en": "Song dynasty founded",
     "cn": "赵匡胤建宋", "cnD": "结束五代分裂，重文轻武；此后活字印刷、纸币与市民文化在宋代展开。",
     "wd": "拜占庭与伊斯兰世界", "wdD": "拜占庭在马其顿王朝下复兴，伊斯兰世界学术繁荣，欧洲仍在中世纪早期。",
     "cn_en": "Zhao Kuangyin founds Song", "wd_en": "Byzantium and the Islamic world",
     "x": "宋的城市与商业在当时世界相当靠前——只是它的对手不在海上，而在北方的草原。",
     "x_en": "Song cities and commerce lead the world — its rivals come from the northern steppe, not the sea."},
    {"y": 1368, "t": "明朝建立", "t_en": "Ming dynasty founded",
     "cn": "朱元璋建明", "cnD": "驱逐蒙元、重建汉人王朝；郑和下西洋将在四十年后启程。",
     "wd": "欧洲中世纪晚期", "wdD": "黑死病余波未平，百年战争进行中，文艺复兴在意大利萌芽。",
     "cn_en": "Zhu Yuanzhang founds Ming", "wd_en": "Late medieval Europe",
     "x": "明立国时欧洲刚被黑死病打穿——两条曲线此后两百年走向完全相反的方向。",
     "x_en": "Ming is founded just after the Black Death; the two curves diverge for the next two centuries."},
    {"y": 1440, "t": "印刷与大航海前夜", "t_en": "Print and the eve of exploration",
     "cn": "明朝中期", "cnD": "郑和下西洋已经结束，海禁收紧，明朝转向内敛。",
     "wd": "古腾堡印刷机 · 文艺复兴", "wdD": "活字印刷在欧洲扩散，半个世纪后哥伦布将启程。",
     "cn_en": "Mid-Ming turning inward", "wd_en": "Gutenberg press; Renaissance",
     "x": "活字印刷中国早有（北宋毕昇），但字母文字+印刷机的组合在欧洲引爆了复制成本革命。",
     "x_en": "China had movable type centuries earlier; alphabet + press exploded copying costs in Europe."},
    {"y": 1644, "t": "清朝入关", "t_en": "Qing enters China proper",
     "cn": "明亡清兴", "cnD": "李自成破北京，吴三桂引清军入关，满洲政权开始统治中国。",
     "wd": "英国内战 · 科学革命前夜", "wdD": "英国内战进行中，三十年战争接近尾声，牛顿将在两年后出生。",
     "cn_en": "Ming falls, Qing rises", "wd_en": "English Civil War; Newton born two years later",
     "x": "同一年代：一边是王朝更替的旧剧本，一边是议会与国王开战的新剧本。",
     "x_en": "Same decade: an old dynastic script in China, parliament vs king in England."},
    {"y": 1687, "t": "牛顿《原理》", "t_en": "Newton's Principia",
     "cn": "清康熙年间", "cnD": "三藩已平，康熙亲政，传统农耕帝国运转平稳。",
     "wd": "牛顿发表《自然哲学的数学原理》", "wdD": "科学革命完成奠基，宇宙第一次被一套力学规律完整描述。",
     "cn_en": "Kangxi reign, empire running smoothly", "wd_en": "Newton publishes the Principia",
     "x": "同一年的两端：一边在完善旧秩序，一边写出了新世界的公式。曲线从这里开始分叉。",
     "x_en": "One end perfects the old order; the other writes the new world's formula. The curves fork here."},
    {"y": 1760, "t": "工业革命", "t_en": "Industrial Revolution",
     "cn": "清乾隆盛世", "cnD": "人口突破两亿，疆域与经济总量居世界前列，表面上是盛世顶点。",
     "wd": "英国工业革命展开", "wdD": "蒸汽机与工厂制开始重构生产——人类发展曲线在此陡然拐弯。",
     "cn_en": "Qianlong's prosperous age", "wd_en": "Industrial Revolution unfolds in Britain",
     "x": "乾隆的盛世与英国的工厂在同一年代：总量最大的一方，输给了增速拐弯的一方。",
     "x_en": "Qianlong's peak vs British factories: the largest total loses to the bending growth curve."},
    {"y": 1840, "t": "鸦片战争", "t_en": "First Opium War",
     "cn": "鸦片战争爆发", "cnD": "英国舰队以工业化武力打开中国大门，条约体系开始，近代史开端。",
     "wd": "工业化扩散 · 帝国扩张", "wdD": "铁路与蒸汽船扩散，欧洲列强把工业优势转化为全球殖民扩张。",
     "cn_en": "Opium War begins", "wd_en": "Industrialisation spreads, empires expand",
     "x": "1760年拐弯的曲线，80年后以炮舰的形式抵达中国海岸——差距第一次被量化成条约。",
     "x_en": "The curve that bent in 1760 arrives on China's coast as gunboats 80 years later."},
    {"y": 1912, "t": "清帝退位 · 民国建立", "t_en": "Qing abdication, Republic founded",
     "cn": "帝制结束", "cnD": "宣统退位，两千多年帝制终结，共和实验开始。",
     "wd": "一战前夜的欧洲", "wdD": "列强同盟对峙，军备竞赛加速，两年后第一次世界大战爆发。",
     "cn_en": "Two millennia of empire end", "wd_en": "Europe on the eve of WWI",
     "x": "中国结束帝制的同一年，欧洲的帝国们正排队走向毁灭。",
     "x_en": "The year China ends its empire, Europe's empires queue up for destruction."},
    {"y": 1945, "t": "二战结束", "t_en": "World War II ends",
     "cn": "抗日战争胜利", "cnD": "十四年抗战结束，中国成为联合国安理会常任理事国。",
     "wd": "二战结束 · 核时代开启", "wdD": "广岛长崎之后，人类第一次拥有自我毁灭的现成手段。",
     "cn_en": "Victory in the war against Japan", "wd_en": "WWII ends; nuclear age begins",
     "x": "从这一年起，「发展多快」和「能不能刹住」成为同一个问题。",
     "x_en": "From this year, 'how fast' and 'can we brake' become the same question."},
    {"y": 1949, "t": "中华人民共和国成立", "t_en": "People's Republic of China founded",
     "cn": "新中国成立", "cnD": "中华人民共和国成立，工业化追赶的长跑开始。",
     "wd": "冷战格局成形", "wdD": "北约成立，苏联原子弹试爆成功，冷战全面展开。",
     "cn_en": "PRC founded; industrial catch-up begins", "wd_en": "NATO founded; Soviet atomic bomb",
     "x": "新中国成立的同一年，冷战的两极都握住了核武器——追赶者要在巨人的阴影里跑。",
     "x_en": "The year the PRC is founded, both Cold War poles hold the bomb."},
    {"y": 1969, "t": "登月与互联网种子", "t_en": "Moon landing and the seed of the internet",
     "cn": "文革中期 · 两弹一星", "cnD": "中国在政治运动中推进两弹一星，工业体系艰难成型。",
     "wd": "阿波罗登月 · ARPANET开通", "wdD": "人类登上月球；同年互联网的前身联通四个节点。",
     "cn_en": "Two Bombs, One Satellite amid upheaval", "wd_en": "Apollo landing; ARPANET switches on",
     "x": "同一年：一边把人送上月球，一边埋下连接所有人的网络——两件事都通向今天。",
     "x_en": "Same year: humans reach the Moon and switch on the network that will connect everyone."},
    {"y": 2026, "t": "今天", "t_en": "Today",
     "cn": "AI竞赛中的中国", "cnD": "中国与美国是人工智能竞赛的两极，芯片、模型与治理规则之争持续。",
     "wd": "AI竞赛中的世界", "wdD": "前沿实验室讨论的不再只是能力，还有节奏、核查与谁来定规则。",
     "cn_en": "China in the AI race", "wd_en": "The world in the AI race",
     "x": "30万年的对照表收在这一年：差距第一次以「年」而不是「千年」计算。",
     "x_en": "300,000 years of contrast end here: gaps are now measured in years, not millennia."},
]

# Keyword -> year mapping 关键词映射（事件/人物/概念）
KEYWORDS = {
    "智人": -300000, "homo sapiens": -300000,
    "山顶洞": -32000, "洞穴": -32000, "cave": -32000,
    "农业革命": -10000, "农业": -10000, "agriculture": -10000, "farming": -10000,
    "杰里科": -7000, "jericho": -7000, "裴李岗": -7000,
    "仰韶": -5000, "半坡": -5000, "yangshao": -5000,
    "文字": -3300, "楔形": -3300, "writing": -3300, "cuneiform": -3300, "良渚": -3300, "liangzhu": -3300,
    "埃及统一": -3100, "纳尔迈": -3100, "narmer": -3100,
    "印度河": -2600, "摩亨佐": -2600, "哈拉帕": -2600, "indus": -2600, "harappa": -2600,
    "金字塔": -2560, "胡夫": -2560, "pyramid": -2560, "khufu": -2560,
    "萨尔贡": -2334, "阿卡德": -2334, "sargon": -2334, "akkad": -2334,
    "乌尔纳姆": -2100, "舒尔吉": -2100, "ur-nammu": -2100, "法典": -1754,
    "汉谟拉比": -1754, "hammurabi": -1754, "巴比伦": -1754, "babylon": -1754, "二里头": -1754, "夏朝": -1754,
    "赫梯": -1595, "hittite": -1595, "商朝": -1595, "商汤": -1595,
    "卡迭石": -1274, "拉美西斯": -1274, "kadesh": -1274, "ramesses": -1274, "妇好": -1274,
    "甲骨文": -1250, "oracle": -1250, "殷墟": -1250,
    "牧野": -1046, "西周": -1046, "周朝": -1046,
    "亚述": -911, "assyria": -911, "尼尼微": -911,
    "新巴比伦": -626, "尼布甲尼撒": -626, "nebuchadnezzar": -626, "黄道": -626, "zodiac": -626,
    "孔子": -551, "confucius": -551, "佛陀": -551, "释迦牟尼": -551, "buddha": -551,
    "毕达哥拉斯": -551, "pythagoras": -551, "轴心": -551, "axial": -551,
    "马拉松": -490, "marathon": -490,
    "秦统一": -221, "秦始皇": -221, "秦朝": -221, "qin": -221,
    "造纸": 105, "蔡伦": 105, "paper": 105, "罗马": 105, "rome": 105, "汉朝": 105,
    "唐朝": 618, "唐": 618, "tang": 618, "伊斯兰": 618, "islam": 618, "穆罕默德": 618,
    "宋朝": 960, "宋": 960, "song": 960,
    "明朝": 1368, "明": 1368, "ming": 1368, "朱元璋": 1368,
    "印刷": 1440, "古腾堡": 1440, "gutenberg": 1440, "郑和": 1440,
    "清朝": 1644, "清": 1644, "qing": 1644, "明亡": 1644,
    "牛顿": 1687, "newton": 1687, "康熙": 1687,
    "工业革命": 1760, "industrial revolution": 1760, "乾隆": 1760, "蒸汽机": 1760,
    "鸦片战争": 1840, "opium": 1840,
    "民国": 1912, "退位": 1912, "辛亥": 1912,
    "二战": 1945, "抗战": 1945, "world war": 1945,
    "新中国": 1949, "中华人民共和国": 1949,
    "登月": 1969, "阿波罗": 1969, "moon": 1969, "apollo": 1969, "互联网": 1969, "internet": 1969,
    "今天": 2026, "现在": 2026, "today": 2026, "ai": 2026, "人工智能": 2026,
    "苏美尔": -3300, "sumer": -3300, "埃及": -2560, "egypt": -2560,
    "加喜特": -1250, "kassite": -1250, "波斯": -551, "persia": -551,
}

# ----------------------------------------------------------------------
# Logic layer 逻辑层（纯函数，可独立测试，不依赖 uagents）
# ----------------------------------------------------------------------
def detect_lang(text):
    """Chinese if any CJK char present, else English. 有汉字答中文。"""
    return "zh" if re.search(r"[\u4e00-\u9fff]", text or "") else "en"


def parse_year(text):
    """Extract a year from free text. Returns int year (negative = BC) or None.

    支持：前1754 / 公元前221年 / 221 BC / 221 BCE / 618 AD / 618 CE /
          公元618年 / 618年 / -221 / 3万年前 / 30万年前 / 裸数字 618、2026
    """
    if not text:
        return None
    t = text.strip()

    # X万年前 / X万年以前
    m = re.search(r"(\d+(?:\.\d+)?)\s*万年\s*前", t)
    if m:
        return int(round(NOW_YEAR - float(m.group(1)) * 10000))
    # X年前 (only when large, to avoid "3年前" meaning recent past)
    m = re.search(r"(\d{4,})\s*年\s*前", t)
    if m:
        return int(NOW_YEAR - int(m.group(1)))

    # 公元前 / 前 + number (require 前 directly before digits, optional 公元)
    m = re.search(r"(?:公元)?前\s*(\d{1,6})\s*年?", t)
    if m:
        return -int(m.group(1))

    # number + BC/BCE
    m = re.search(r"(\d{1,6})\s*(?:BC|BCE)\b", t, re.IGNORECASE)
    if m:
        return -int(m.group(1))
    # number + AD/CE
    m = re.search(r"(\d{1,4})\s*(?:AD|CE)\b", t, re.IGNORECASE)
    if m:
        return int(m.group(1))

    # negative number -221 (not part of a range like 618-907: require
    # start/space/paren before the minus)
    m = re.search(r"(?:^|[\s(（])-\s*(\d{1,6})\b", t)
    if m:
        return -int(m.group(1))

    # 公元X年 / X年
    m = re.search(r"(?:公元\s*)?(\d{1,4})\s*年", t)
    if m:
        return int(m.group(1))

    # bare number (3-6 digits, or 1-2 digits only if whole input is numeric)
    m = re.search(r"\b(\d{3,6})\b", t)
    if m:
        return int(m.group(1))
    if re.fullmatch(r"\d{1,2}", t):
        return int(t)
    return None


def match_keyword(text):
    """Match event/person keywords. Returns year or None. Longest match wins."""
    if not text:
        return None
    low = text.lower()
    best = None
    for kw, year in KEYWORDS.items():
        if len(kw) == 1 and len(text.strip()) > 2:
            continue  # avoid 明天/清晨 type false hits; bare 唐/宋/明/清 still work
        if re.fullmatch(r"[a-z ]+", kw):
            hit = re.search(r"\b" + re.escape(kw) + r"\b", low) is not None
        else:
            hit = kw in low
        if hit and (best is None or len(kw) > len(best[0])):
            best = (kw, year)
    return best[1] if best else None


def find_period(periods, year):
    for p in periods:
        if p["s"] <= year < p["e"]:
            return p
    return periods[0] if year < periods[0]["s"] else periods[-1]


def nearest_event(year):
    return min(EVENTS, key=lambda e: abs(e["y"] - year))


def event_at(year):
    for e in EVENTS:
        if e["y"] == year:
            return e
    return None


def log_position(year):
    """Position 0..1 on the log timeline (0 = 300,000 years ago, 1 = today)."""
    ago = max(1, NOW_YEAR - year)
    lo, hi = math.log10(1), math.log10(NOW_YEAR - MIN_YEAR)
    return 1 - (math.log10(ago) - lo) / (hi - lo)


def fmt_year(year, lang="zh"):
    if lang == "zh":
        return "公元前%d年" % -year if year < 0 else "公元%d年" % year
    return "%d BC" % -year if year < 0 else "AD %d" % year


def fmt_ago(year, lang="zh"):
    ago = NOW_YEAR - year
    if lang == "zh":
        if ago >= 10000:
            return "约%.1f万年前" % (ago / 10000)
        return "约%d年前" % ago if ago > 0 else "今年"
    if ago >= 10000:
        return "~%.0f years ago" % ago
    return "~%d years ago" % ago if ago > 0 else "this year"


def timeline_link(year):
    sep = "&" if "?" in TIMELINE_URL else "?"
    return "%s%syear=%d&utm_source=asi1&utm_medium=agent" % (TIMELINE_URL, sep, year)


def build_answer(year, lang="zh", llm_comment=None):
    """Core tool execution: retrieve node + align periods + log position,
    then render a structured bilingual answer. Returns markdown text."""
    year = max(MIN_YEAR, min(MAX_YEAR, int(year)))
    ev = event_at(year)
    near = nearest_event(year)
    cp = find_period(CN_PERIODS, year)
    wp = find_period(WD_PERIODS, year)
    pos = log_position(year)
    # A year counts as "on a node" if exact, or within tolerance like the web app
    on_node = ev is not None or abs(near["y"] - year) <= max(30, abs(year) * 0.02)
    node = ev if ev is not None else (near if on_node else None)
    approx = node is not None and node["y"] != year

    if lang == "zh":
        lines = []
        head = "📍 **%s**（%s）" % (fmt_year(year), fmt_ago(year))
        if node:
            head += " · 节点「%s」%s" % (node["t"], "（约）" if approx else "")
        lines.append(head)
        lines.append("🛠 检索 %d 个节点 → 时段对齐 → 对数轴定位（30万年尺度 %.1f%% 处）"
                     % (len(EVENTS), pos * 100))
        if node:
            lines.append("\n🇨🇳 **中国 · %s**\n%s——%s" % (cp["n"], node["cn"], node["cnD"]))
            lines.append("\n🌍 **世界 · %s**\n%s——%s" % (wp["n"], node["wd"], node["wdD"]))
            lines.append("\n🔍 **对照**：%s" % node["x"])
        else:
            lines.append("\n🇨🇳 **中国 · %s**\n%s" % (cp["n"], cp["d"]))
            if cp.get("t"):
                lines.append(cp["t"])
            lines.append("\n🌍 **世界 · %s**\n%s" % (wp["n"], wp["d"]))
            if wp.get("t"):
                lines.append(wp["t"])
            lines.append("\n🔍 **对照**：这一年没有单独节点（约）。最近的节点是%s「%s」，相差约%d年。"
                         "两边时段合看：%s 对 %s。"
                         % (fmt_year(near["y"]), near["t"], abs(near["y"] - year), cp["n"], wp["n"]))
        if llm_comment:
            lines.append("\n💡 %s" % llm_comment)
        lines.append("\n📈 在对数时间轴上看它在30万年中的位置：%s" % timeline_link(year))
        lines.append("再问一个年份或事件试试，如「前551年」「金字塔」「1840年」；"
                     "也可以问「再往前一个节点」同类的年份。")
        return "\n".join(lines)

    lines = []
    head = "📍 **%s** (%s)" % (fmt_year(year, "en"), fmt_ago(year, "en"))
    if node:
        head += " · Node: %s%s" % (node["t_en"], " (approx.)" if approx else "")
    lines.append(head)
    lines.append("🛠 Searched %d nodes → aligned periods → log-scale position "
                 "(%.1f%% across 300,000 years)" % (len(EVENTS), pos * 100))
    if node:
        lines.append("\n🇨🇳 **China · %s**\n%s" % (cp["n_en"], node["cn_en"]))
        lines.append("\n🌍 **World · %s**\n%s" % (wp["n_en"], node["wd_en"]))
        lines.append("\n🔍 **Contrast**: %s" % node["x_en"])
    else:
        lines.append("\n🇨🇳 **China · %s**\n%s" % (cp["n_en"], cp["d_en"]))
        lines.append("\n🌍 **World · %s**\n%s" % (wp["n_en"], wp["d_en"]))
        lines.append("\n🔍 **Contrast**: no dedicated node this year (approx.). "
                     "Nearest node: %s, %s, about %d years away. Periods side by side: %s vs %s."
                     % (fmt_year(near["y"], "en"), near["t_en"],
                        abs(near["y"] - year), cp["n_en"], wp["n_en"]))
    if llm_comment:
        lines.append("\n💡 %s" % llm_comment)
    lines.append("\n📈 See it on the logarithmic timeline: %s" % timeline_link(year))
    lines.append("Try another year or event, e.g. \"551 BC\", \"pyramid\", \"1840\".")
    return "\n".join(lines)


def usage_text(lang="zh"):
    if lang == "zh":
        return ("我是「同期年表」：问我任意年份或事件，我给你同一时刻中国与世界的并排对照。\n\n"
                "示例问法：\n"
                "· 公元前1754年，中国和世界各在发生什么？\n"
                "· 221 BC\n"
                "· 618年\n"
                "· 孔子 / 汉谟拉比 / 金字塔 / 秦统一\n"
                "· 30万年前\n\n"
                "范围：公元前300000年 — 公元2026年，年份多为约数。")
    return ("I'm Tongqi Timeline: ask me any year or event and I'll show China and "
            "the wider world side by side at the same moment.\n\n"
            "Examples:\n"
            "· What was happening in China and the world in 1754 BC?\n"
            "· 221 BC\n"
            "· AD 618\n"
            "· Confucius / Hammurabi / pyramid / Qin\n"
            "· 300000 years ago\n\n"
            "Range: 300,000 BC – AD 2026; early dates are approximate.")


def answer_query(text, llm_comment_fn=None):
    """Full pipeline: parse -> retrieve/align -> render. Pure and testable.

    llm_comment_fn(year, lang) may return an extra comment line or None;
    it is only called for on-node answers and must never raise.
    """
    lang = detect_lang(text)
    year = parse_year(text)
    if year is None:
        year = match_keyword(text)
    if year is None:
        return usage_text(lang)
    comment = None
    if llm_comment_fn is not None:
        try:
            comment = llm_comment_fn(year, lang)
        except Exception:
            comment = None
    return build_answer(year, lang, llm_comment=comment)


# ----------------------------------------------------------------------
# Optional LLM polish 可选 LLM 点评
# Agentverse hosted agents get ASI1_API_KEY / ASI1_BASE_URL injected into
# the environment (Fetch.ai docs, ASI-compatible uAgents example; model
# name "asi1", OpenAI-compatible client). Defensive: any absence or
# failure returns None and the embedded comment stands alone.
# ----------------------------------------------------------------------
def llm_comment(year, lang):
    api_key = os.environ.get("ASI1_API_KEY")
    if not api_key:
        return None
    node = event_at(year) or nearest_event(year)
    cp = find_period(CN_PERIODS, year)
    wp = find_period(WD_PERIODS, year)
    if lang == "zh":
        prompt = (
            "你是一位历史对照讲解员。只根据以下事实，用一句中文（不超过60字）"
            "点出这一年中国与世界对照最值得注意的一点，不要编造新事实：\n"
            "年份：%s；中国：%s，%s；世界：%s，%s；已有对照：%s"
            % (fmt_year(year), cp["n"], node["cn"], wp["n"], node["wd"], node["x"]))
    else:
        prompt = (
            "You are a comparative-history guide. Using ONLY these facts, give one "
            "English sentence (max 30 words) on the most striking China-vs-world "
            "contrast this year. Do not invent facts:\n"
            "Year: %s; China: %s, %s; World: %s, %s; Contrast: %s"
            % (fmt_year(year, "en"), cp["n_en"], node["cn_en"],
               wp["n_en"], node["wd_en"], node["x_en"]))
    try:
        from openai import OpenAI
        client = OpenAI(
            api_key=api_key,
            base_url=os.environ.get("ASI1_BASE_URL", "https://api.asi1.ai/v1"),
            timeout=20,
        )
        resp = client.chat.completions.create(
            model="asi1",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
        )
        text = (resp.choices[0].message.content or "").strip()
        return text or None
    except Exception:
        return None


# ----------------------------------------------------------------------
# Agent Chat Protocol layer 协议层
# Only wired up when uagents is available (Agentverse hosted runtime).
# Locally, importing this module just exposes the logic layer for tests.
# ----------------------------------------------------------------------
try:
    from uagents import Agent, Context, Protocol
    from uagents_core.contrib.protocols.chat import (
        ChatAcknowledgement,
        ChatMessage,
        EndSessionContent,
        TextContent,
        chat_protocol_spec,
    )

    agent = Agent()  # hosted mode: platform presets name/seed/address
    chat_proto = Protocol(spec=chat_protocol_spec)


    def _reply(text):
        return ChatMessage(
            timestamp=datetime.now(timezone.utc),
            msg_id=__import__("uuid").uuid4(),
            content=[TextContent(type="text", text=text),
                     EndSessionContent(type="end-session")],
        )


    @chat_proto.on_message(ChatMessage)
    async def handle_message(ctx: Context, sender: str, msg: ChatMessage):
        await ctx.send(sender, ChatAcknowledgement(
            timestamp=datetime.now(timezone.utc),
            acknowledged_msg_id=msg.msg_id,
        ))
        query = msg.text() or ""
        ctx.logger.info("query received: %s", query[:120])
        try:
            answer = answer_query(query, llm_comment_fn=llm_comment)
        except Exception as exc:  # never leave the user without a reply
            ctx.logger.exception("answer failed: %s", exc)
            answer = usage_text(detect_lang(query))
        await ctx.send(sender, _reply(answer))


    @chat_proto.on_message(ChatAcknowledgement)
    async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
        ctx.logger.info("ack from %s for %s", sender, msg.acknowledged_msg_id)


    agent.include(chat_proto, publish_manifest=True)

except ImportError:
    # Local test environment without uagents: logic layer only.
    agent = None
