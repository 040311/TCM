# -*- coding: utf-8 -*-
"""Download verified herb images and store them with Chinese herb names.

The app reads ``static/images/herbs/manifest.json``.  Each manifest key is the
herb name from the knowledge base, and each image file is named directly as the
Chinese herb name, for example ``黄芪.jpg``.
"""

from __future__ import annotations

import argparse
import html
import json
import mimetypes
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from api import traditional_chinese_medicine
from backend import database


IMAGE_DIR = PROJECT_ROOT / "static" / "images" / "herbs"
MANIFEST_PATH = IMAGE_DIR / "manifest.json"
USER_AGENT = "TCMGynKG/1.0 (graduation project image enrichment; contact: local)"
HKBU_CMSD_BASE = "https://sys01.lib.hkbu.edu.hk/cmed/cmsd"
HKBU_CMSD_SOURCE = "香港浸会大学中药标本数据库"

BAD_TITLE_PATTERNS = (
    "yin", "yang", "taijitu", "bagua", "symbol", "logo", "flag", "map",
    "chemical", "structure", "formula", "molecule", "portrait", "person",
    "actor", "actress", "singer", "movie", "video", "poster", "station",
    "alkaloid", "lactone", "tetrahydropalmatine", "costunolide",
    "太极", "阴阳", "八卦", "符号", "标志", "地图", "化学", "结构",
    "分子", "人物", "肖像", "演员", "电影", "海报", "车站", "地铁站",
    "乙素", "内酯", "生物碱",
)

MANUAL_IMAGE_SOURCES: dict[str, dict[str, str]] = {
    "冬瓜皮": {
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/d/dd/%E5%86%AC%E7%93%9C%E6%9E%9C%E5%AF%A6.jpg/960px-%E5%86%AC%E7%93%9C%E6%9E%9C%E5%AF%A6.jpg",
        "page_title": "冬瓜（冬瓜皮来源植物参考图）",
        "page_url": "https://zh.wikipedia.org/wiki/%E5%86%AC%E7%93%9C",
        "source_site": "zh.wikipedia.org",
    },
    "制何首乌": {
        "source_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/images/d00555.jpg",
        "page_title": "何首乌药材标本（制何首乌参考）",
        "page_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/detail.php?herb_id=D00555",
        "source_site": "香港浸会大学中药标本数据库",
    },
    "枇杷叶": {
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/39/Eriobotrya_japonica2.jpg/960px-Eriobotrya_japonica2.jpg",
        "page_title": "枇杷（枇杷叶来源植物参考图）",
        "page_url": "https://zh.wikipedia.org/wiki/%E6%9E%87%E6%9D%B7",
        "source_site": "zh.wikipedia.org",
    },
    "炮姜": {
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3d/Ginger_rhizome.jpg/960px-Ginger_rhizome.jpg",
        "page_title": "炮姜（姜根参考图）",
        "page_url": "https://zh.wikipedia.org/wiki/%E7%94%9F%E8%96%91",
        "source_site": "zh.wikipedia.org",
    },
    "石榴皮": {
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/3/34/Punica_granatum_-_K%C3%B6hler%E2%80%93s_Medizinal-Pflanzen-115.jpg",
        "page_title": "石榴（石榴皮来源植物参考图）",
        "page_url": "https://zh.wikipedia.org/wiki/%E7%9F%B3%E6%A6%B4",
        "source_site": "zh.wikipedia.org",
    },
    "糯稻根": {
        "source_url": "https://koreantk.com/ktkp2014/medicine/image/M0000558/1200x1200/ratio/M0000558_101/jpg.image",
        "page_title": "糯稻根药材图像",
        "page_url": "https://koreantk.com/ktkp2014/medicine/medicine-view.view?medCd=M0000558",
        "source_site": "Korean Traditional Knowledge Portal",
    },
    "胆南星": {
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/5/54/Arisaema_heterophyllum%2C_RBGE_2010.jpg/960px-Arisaema_heterophyllum%2C_RBGE_2010.jpg",
        "page_title": "天南星（胆南星来源药材参考图）",
        "page_url": "https://zh.wikipedia.org/wiki/%E5%A4%A9%E5%8D%97%E6%98%9F",
        "source_site": "zh.wikipedia.org",
    },
    "苦杏仁": {
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/6/66/Apricot_kernel_in_bowl.jpg/960px-Apricot_kernel_in_bowl.jpg",
        "page_title": "杏仁（苦杏仁参考图）",
        "page_url": "https://zh.wikipedia.org/wiki/%E6%9D%8F%E4%BB%81",
        "source_site": "zh.wikipedia.org",
    },
    "荆芥穗": {
        "source_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/images/d00387.jpg",
        "page_title": "荆芥药材标本（荆芥穗参考）",
        "page_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/detail.php?herb_id=D00387",
        "source_site": "香港浸会大学中药标本数据库",
    },
    "莲子心": {
        "source_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/images/d00514.jpg",
        "page_title": "莲子药材标本（莲子心参考）",
        "page_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/detail.php?herb_id=D00514",
        "source_site": "香港浸会大学中药标本数据库",
    },
    "青皮": {
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/1/15/PRC_Xinhui_Mandarin_orange_peels_a.jpg",
        "page_title": "柑橘果皮（青皮参考图）",
        "page_url": "https://zh.wikipedia.org/wiki/%E9%99%B3%E7%9A%AE",
        "source_site": "zh.wikipedia.org",
    },
    "麻黄根": {
        "source_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/images/d00386.jpg",
        "page_title": "麻黄药材标本（麻黄根参考）",
        "page_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/detail.php?herb_id=D00386",
        "source_site": "香港浸会大学中药标本数据库",
    },
    "龙血竭": {
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/9/97/Dragon%27s_blood_%28Daemomorops_draco%29.jpg/960px-Dragon%27s_blood_%28Daemomorops_draco%29.jpg",
        "page_title": "Dragon's blood (Daemomorops draco)",
        "page_url": "https://commons.wikimedia.org/wiki/File:Dragon%27s_blood_(Daemomorops_draco).jpg",
        "source_site": "commons.wikimedia.org",
    },
    "木香": {
        "source_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/images/d00624.jpg",
        "page_title": "木香药材标本",
        "page_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/detail.php?qry=%E6%9C%A8%E9%A6%99&lang=chs&sort=name_chi&herb_id=D00624",
        "source_site": "香港浸会大学中药标本数据库",
    },
    "延胡索": {
        "source_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/images/d00615.jpg",
        "page_title": "延胡索药材标本",
        "page_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/detail.php?qry=%E5%BB%B6%E8%83%A1%E7%B4%A2&lang=chs&sort=name_chi&herb_id=D00615",
        "source_site": "香港浸会大学中药标本数据库",
    },
    "五灵脂": {
        "source_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/images/d00527.jpg",
        "page_title": "五灵脂药材标本",
        "page_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/detail.php?qry=%E4%BA%94%E7%81%B5%E8%84%82&lang=chs&sort=name_chi&herb_id=D00527",
        "source_site": "香港浸会大学中药标本数据库",
    },
    "蒲黄": {
        "source_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/images/d00475.jpg",
        "page_title": "蒲黄药材标本",
        "page_url": "https://sys01.lib.hkbu.edu.hk/cmed/cmsd/detail.php?qry=%E8%92%B2%E9%BB%84&lang=chs&sort=name_chi&herb_id=D00475",
        "source_site": "香港浸会大学中药标本数据库",
    },
    "煨姜": {
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3d/Ginger_rhizome.jpg/960px-Ginger_rhizome.jpg",
        "page_title": "煨姜（姜根参考图）",
        "page_url": "https://zh.wikipedia.org/wiki/%E7%94%9F%E8%96%91",
        "source_site": "zh.wikipedia.org",
    },
}

HERB_SEARCH_ALIASES: dict[str, list[str]] = {
    "三棱": ["Sparganium stoloniferum", "burreed rhizome"],
    "丝瓜络": ["Luffa cylindrica fiber", "loofah sponge"],
    "丹参": ["Salvia miltiorrhiza", "red sage root"],
    "丹皮": ["牡丹皮", "Moutan cortex", "Paeonia suffruticosa root bark", "Paeonia suffruticosa"],
    "乌梅": ["Prunus mume fruit", "Chinese black plum"],
    "乌药": ["Lindera aggregata", "Lindera strychnifolia", "Radix Linderae", "lindera root"],
    "乳香": ["frankincense resin", "Boswellia sacra resin"],
    "五味子": ["Schisandra chinensis", "schisandra berries"],
    "五灵脂": ["五靈脂", "wulingzhi", "Trogopterus xanthipes", "flying squirrel feces"],
    "人参": ["Panax ginseng", "ginseng root"],
    "人参叶": ["Panax ginseng leaves", "ginseng leaf"],
    "仙茅": ["Curculigo orchioides", "curculigo rhizome"],
    "仙鹤草": ["Agrimonia pilosa", "agrimony herb"],
    "何首乌": ["Polygonum multiflorum", "Fallopia multiflora root", "fo-ti"],
    "佩兰": ["Eupatorium fortunei", "Eupatorii Herba"],
    "僵蚕": ["Bombyx batryticatus", "stiff silkworm"],
    "全蝎": ["Buthus martensii", "scorpion 中药"],
    "六神曲": ["神曲", "Massa Medicata Fermentata"],
    "冬瓜子": ["Benincasa hispida seed", "winter melon seed"],
    "冬瓜皮": ["Benincasa hispida peel", "wax gourd peel"],
    "刘寄奴": ["Artemisia anomala", "Liu Ji Nu"],
    "制何首乌": ["Polygonum multiflorum prepared", "prepared fo-ti"],
    "北沙参": ["Glehnia littoralis root", "Glehnia"],
    "千里光": ["Senecio scandens", "climbing groundsel"],
    "升麻": ["Cimicifuga foetida", "Cimicifuga rhizome"],
    "半夏": ["Pinellia ternata", "rhizoma pinelliae"],
    "半枝莲": ["Scutellaria barbata", "barbed skullcap"],
    "南沙参": ["Adenophora stricta", "Adenophorae Radix"],
    "厚朴": ["Magnolia officinalis bark", "Magnoliae officinalis cortex"],
    "合欢皮": ["Albizia julibrissin bark", "albizia bark"],
    "合欢花": ["Albizia julibrissin flower", "albizia flower"],
    "吴茱萸": ["Tetradium ruticarpum", "Evodia rutaecarpa fruit"],
    "土茯苓": ["Smilax glabra", "Smilax rhizome"],
    "土鳖虫": ["Eupolyphaga sinensis", "ground beetle"],
    "地榆": ["Sanguisorba officinalis", "Sanguisorba root"],
    "地肤子": ["Kochia scoparia fruit", "Bassia scoparia fruit"],
    "地骨皮": ["Lycium barbarum root bark", "Lycii cortex"],
    "地龙": ["Pheretima earthworm", "earthworm 中药"],
    "墨旱莲": ["Eclipta prostrata", "Eclipta alba"],
    "夏枯草": ["Prunella vulgaris", "selfheal spike"],
    "大枣": ["红枣", "Ziziphus jujuba fruit", "jujube fruit"],
    "大腹皮": ["Areca catechu pericarp", "Arecae pericarpium"],
    "大血藤": ["Sargentodoxa cuneata", "Sargentodoxae caulis"],
    "天花粉": ["Trichosanthes kirilowii root", "Trichosanthis radix"],
    "天麻": ["Gastrodia elata", "Gastrodiae rhizoma"],
    "太子参": ["Pseudostellaria heterophylla", "Pseudostellariae radix"],
    "女贞子": ["Ligustrum lucidum fruit", "Ligustri lucidi fructus"],
    "姜黄": ["Curcuma longa", "turmeric rhizome"],
    "小茴香": ["Foeniculum vulgare", "fennel seed"],
    "山楂": ["Crataegus pinnatifida", "Chinese hawthorn fruit"],
    "山茱萸": ["Cornus officinalis", "Corni fructus"],
    "山药": ["Dioscorea polystachya", "Chinese yam"],
    "山银花": ["Lonicera confusa", "Lonicerae flos"],
    "川楝子": ["Melia toosendan fruit", "Toosendan fructus"],
    "川牛膝": ["Cyathula officinalis", "Cyathulae radix"],
    "川芎": ["Ligusticum chuanxiong", "Ligusticum striatum", "Chuanxiong rhizome"],
    "巴戟天": ["Morinda officinalis", "Morindae radix"],
    "干姜": ["Zingiber officinale dried ginger", "dried ginger root"],
    "延胡索": ["Corydalis yanhusuo", "Corydalis rhizome"],
    "当归": ["Angelica sinensis", "dong quai root"],
    "忍冬藤": ["Lonicera japonica stem", "honeysuckle stem"],
    "昆布": ["Laminaria japonica", "kelp 中药"],
    "月季花": ["Rosa chinensis flower", "China rose flower"],
    "木瓜": ["Chaenomeles speciosa fruit", "Chaenomelis fructus"],
    "木通": ["Akebia quinata", "Akebia stem", "Caulis Akebiae"],
    "木香": ["Aucklandia costus", "Saussurea costus", "costus root"],
    "杜仲": ["Eucommia ulmoides", "Eucommia bark"],
    "枇杷叶": ["Eriobotrya japonica leaf", "loquat leaf"],
    "枳壳": ["Citrus aurantium fruit", "Fructus Aurantii"],
    "枳实": ["Citrus aurantium immature fruit", "Aurantii fructus immaturus"],
    "枸杞": ["Lycium barbarum", "goji berry"],
    "枸杞子": ["Lycium barbarum fruit", "goji berry fruit"],
    "柏子仁": ["Platycladus orientalis seed", "Platycladi semen"],
    "柴胡": ["Bupleurum chinense", "Bupleurum root"],
    "栀子": ["Gardenia jasminoides fruit", "Gardenia fruit"],
    "桂枝": ["Cinnamomum cassia twig", "cassia twig"],
    "桃仁": ["Prunus persica seed", "peach kernel"],
    "桑叶": ["Morus alba leaf", "mulberry leaf"],
    "桑寄生": ["Taxillus chinensis", "Scurrula parasitica", "Chinese mistletoe"],
    "桑椹": ["Morus alba fruit", "mulberry fruit"],
    "桑白皮": ["Morus alba root bark", "Mori cortex"],
    "桑螵蛸": ["mantis ootheca", "mantis egg case", "螳螂卵鞘"],
    "桔梗": ["Platycodon grandiflorus", "balloon flower root"],
    "槐花": ["Sophora japonica flower", "pagoda tree flower"],
    "槟榔": ["Areca catechu seed", "betel nut"],
    "橘核": ["Citrus reticulata seed", "tangerine seed"],
    "橘皮": ["Citrus reticulata peel", "tangerine peel"],
    "没药": ["myrrh resin", "Commiphora myrrha"],
    "水蛭": ["Hirudo medicinalis", "leech 中药"],
    "沙苑子": ["Astragalus complanatus", "flatstem milkvetch seed"],
    "泽兰": ["Lycopus lucidus", "Lycopi herba"],
    "泽泻": ["Alisma orientale", "Alisma plantago-aquatica", "Alismatis Rhizoma"],
    "浙贝母": ["Fritillaria thunbergii", "Fritillariae thunbergii bulbus"],
    "浮小麦": ["Triticum aestivum light wheat grain"],
    "海藻": ["Sargassum seaweed", "海藻 中药"],
    "海螵蛸": ["cuttlefish bone", "Sepiae endoconcha"],
    "淡竹叶": ["Lophatherum gracile", "Lophatheri herba"],
    "淫羊藿": ["Epimedium brevicornu", "horny goat weed"],
    "潼蒺藜": ["沙苑子", "Astragalus complanatus", "flatstem milkvetch seed"],
    "炙甘草": ["Glycyrrhiza uralensis", "licorice root"],
    "炮姜": ["Zingiber officinale dry-roasted", "ginger root"],
    "煨姜": ["Zingiber officinale ginger root", "ginger root"],
    "熟地": ["熟地黄", "prepared Rehmannia root", "Rehmannia glutinosa root"],
    "熟地黄": ["prepared Rehmannia glutinosa", "Rehmanniae radix preparata"],
    "牛膝": ["Achyranthes bidentata", "Achyranthis radix"],
    "狗脊": ["Cibotium barometz", "Cibotii rhizoma"],
    "独活": ["Angelica pubescens", "Angelicae pubescentis radix"],
    "猪苓": ["Polyporus umbellatus", "Polyporus mushroom"],
    "玄参": ["Scrophularia ningpoensis", "Scrophulariae radix"],
    "玉竹": ["Polygonatum odoratum", "Polygonati odorati rhizoma"],
    "王不留行": ["Vaccaria segetalis", "Vaccariae semen"],
    "玫瑰花": ["Rosa rugosa flower", "Rosae rugosae flos"],
    "瓦楞子": ["Arca clam shell", "Arcae concha"],
    "甘草": ["Glycyrrhiza uralensis", "licorice root"],
    "生地": ["生地黄", "Rehmannia glutinosa", "Rehmannia root"],
    "生姜": ["Zingiber officinale", "ginger root"],
    "白前": ["Cynanchum stauntonii", "Cynanchi stauntonii rhizoma"],
    "白及": ["Bletilla striata", "Bletillae rhizoma"],
    "白扁豆": ["Lablab purpureus", "hyacinth bean"],
    "白术": ["Atractylodes macrocephala", "Atractylodes rhizome"],
    "白芍": ["Paeonia lactiflora root", "white peony root"],
    "白芷": ["Angelica dahurica", "Angelicae dahuricae radix"],
    "白茅根": ["Imperata cylindrica root", "Imperatae rhizoma"],
    "白薇": ["Cynanchum atratum", "Cynanchi atrati radix"],
    "白鲜皮": ["Dictamnus dasycarpus root bark", "Dictamni cortex"],
    "白蒺藜": ["Tribulus terrestris fruit", "Tribulus terrestris"],
    "百合": ["Lilium brownii bulb", "lily bulb"],
    "皂角刺": ["Gleditsia sinensis thorn", "Gleditsiae spina"],
    "知母": ["Anemarrhena asphodeloides", "Anemarrhena rhizome"],
    "砂仁": ["Amomum villosum", "Amomi fructus", "villous amomum fruit"],
    "石斛": ["Dendrobium nobile", "Dendrobii caulis"],
    "石榴皮": ["Punica granatum pericarp", "pomegranate rind"],
    "石菖蒲": ["Acorus tatarinowii", "Acori tatarinowii rhizoma"],
    "竹茹": ["bamboo shavings", "Bambusa textilis", "Caulis Bambusae in Taenia"],
    "紫菀茸": ["紫菀", "Aster tataricus", "Tatarian aster root"],
    "紫石英": ["fluorite mineral", "Fluoritum"],
    "紫花地丁": ["Viola yedoensis", "Violae herba"],
    "紫草": ["Lithospermum erythrorhizon", "Lithospermi radix"],
    "红景天": ["Rhodiola rosea", "Rhodiolae radix"],
    "红花": ["Carthamus tinctorius", "safflower"],
    "绞股蓝": ["Gynostemma pentaphyllum", "jiaogulan"],
    "续断": ["Dipsacus asper", "Dipsaci radix"],
    "羌活": ["Notopterygium incisum", "Notopterygii rhizoma"],
    "肉桂": ["Cinnamomum cassia bark", "cassia bark", "cinnamon bark"],
    "肉苁蓉": ["Cistanche deserticola", "Cistanche tubulosa"],
    "肉豆蔻": ["Myristica fragrans", "nutmeg seed"],
    "胆南星": ["Arisaema bile-treated", "Arisaema with bile"],
    "胡芦巴": ["Trigonella foenum-graecum", "fenugreek seed"],
    "苍术": ["Atractylodes lancea", "Atractylodes lancea rhizome"],
    "苏木": ["Caesalpinia sappan", "Sappan lignum"],
    "苦杏仁": ["Prunus armeniaca seed", "bitter apricot kernel"],
    "茜草": ["Rubia cordifolia", "madder root"],
    "茯神": ["Poria cocos", "Wolfiporia extensa", "Fu Shen"],
    "茯苓": ["Poria cocos", "Wolfiporia extensa", "poria mushroom"],
    "茺蔚子": ["Leonurus japonicus fruit", "motherwort seed"],
    "荆芥": ["Schizonepeta tenuifolia", "Nepeta tenuifolia"],
    "荆芥穗": ["Schizonepeta tenuifolia spike", "Nepetae spica"],
    "荔枝核": ["Litchi chinensis seed", "lychee seed"],
    "荷叶": ["Nelumbo nucifera leaf", "lotus leaf"],
    "莪术": ["Curcuma phaeocaulis", "zedoary rhizome"],
    "莱菔子": ["Raphanus sativus seed", "radish seed"],
    "莲子": ["Nelumbo nucifera seed", "lotus seed"],
    "莲子心": ["Nelumbo nucifera embryo", "lotus plumule"],
    "菟丝子": ["Cuscuta chinensis", "dodder seed"],
    "葛根": ["Pueraria lobata root", "kudzu root"],
    "蒲公英": ["Taraxacum mongolicum", "dandelion herb"],
    "蒲黄": ["Typha pollen", "cattail pollen", "Typha angustifolia"],
    "蒺藜": ["Tribulus terrestris fruit"],
    "薄荷": ["Mentha haplocalyx", "Mentha canadensis", "mint leaves"],
    "薏苡仁": ["Coix lacryma-jobi seed", "Job's tears"],
    "蚕沙": ["silkworm excrement", "Bombycis faeces"],
    "蛇床子": ["Cnidium monnieri fruit", "Cnidii fructus"],
    "补骨脂": ["Psoralea corylifolia", "Psoraleae fructus"],
    "覆盆子": ["Rubus chingii fruit", "Chinese raspberry"],
    "诃子": ["Terminalia chebula fruit", "myrobalan fruit"],
    "败酱草": ["Patrinia scabiosaefolia", "Patriniae herba"],
    "贯众": ["Cyrtomium fortunei", "Cyrtomii rhizoma"],
    "赤芍": ["Paeonia lactiflora root", "red peony root"],
    "路路通": ["Liquidambar formosana fruit", "Liquidambaris fructus"],
    "车前子": ["Plantago asiatica seed", "Plantago seed"],
    "车前草": ["Plantago asiatica herb", "plantain herb"],
    "远志": ["Polygala tenuifolia", "Polygala root"],
    "连翘": ["Forsythia suspensa fruit", "Forsythiae fructus"],
    "透骨草": ["Speranskia tuberculata", "Speranskiae herba"],
    "郁金": ["Curcuma aromatica tuber", "Curcumae radix"],
    "酸枣仁": ["Ziziphus jujuba seed", "sour jujube seed"],
    "重楼": ["Paris polyphylla", "Paridis rhizoma"],
    "金樱子": ["Rosa laevigata fruit", "Cherokee rose fruit"],
    "防风": ["Saposhnikovia divaricata", "Saposhnikoviae radix"],
    "阿胶": ["Ejiao", "donkey-hide gelatin"],
    "附子": ["Aconitum carmichaelii root", "Aconite root"],
    "陈皮": ["dried tangerine peel", "Citrus reticulata peel"],
    "青皮": ["Citrus reticulata immature peel", "Pericarpium Citri Reticulatae Viride"],
    "党参": ["Codonopsis pilosula", "Codonopsis root"],
    "首乌藤": ["Polygonum multiflorum stem", "Polygoni multiflori caulis"],
    "香橼": ["Citrus medica fruit", "citron fruit"],
    "香附": ["Cyperus rotundus rhizome", "Cyperus rotundus"],
    "鳖甲": ["Trionyx sinensis carapace", "soft-shelled turtle shell"],
    "鸡内金": ["chicken gizzard membrane", "Galli gigerii endothelium"],
    "鸡血藤": ["Spatholobus suberectus stem", "Caulis Spatholobi"],
    "鹿茸": ["deer velvet antler", "velvet antler"],
    "鹿衔草": ["Pyrola calliantha", "Pyrolae herba"],
    "鹿角霜": ["Cervi cornu degelatinatum", "deer antler residue"],
    "麦冬": ["Ophiopogon japonicus", "Ophiopogonis radix"],
    "麦芽": ["Hordeum vulgare germinated", "malt 中药"],
    "麻黄根": ["Ephedra sinica root", "Ephedrae radix"],
    "黄柏": ["Phellodendron amurense bark", "Phellodendron chinense"],
    "黄精": ["Polygonatum sibiricum rhizome", "Polygonati rhizoma"],
    "黄芩": ["Scutellaria baicalensis", "Baikal skullcap root"],
    "黄芪": ["Astragalus membranaceus root", "Astragalus propinquus", "astragalus root"],
    "黄连": ["Coptis chinensis", "Coptidis rhizoma"],
    "黑芥穗": ["荆芥穗", "Schizonepeta tenuifolia", "Nepeta tenuifolia"],
    "龙眼肉": ["桂圆肉", "Dimocarpus longan aril", "dried longan"],
    "龙胆草": ["Gentiana scabra", "Gentiana manshurica", "gentian root"],
    "龙血竭": ["Daemonorops draco", "dragon's blood resin"],
    "龟甲": ["Chinemys reevesii plastron", "Testudinis carapax"],
}


def herb_filename(name: str, ext: str) -> str:
    safe_name = re.sub(r'[\\/:*?"<>|]', "", name).strip() or name
    ext = "jpg" if ext.lower() == "jpeg" else ext.lower()
    return f"{safe_name}.{ext}"


def fetch_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as response:
        data = response.read()
    return data.decode("utf-8", errors="replace")


def strip_html(text: str) -> str:
    clean = re.sub(r"<[^>]+>", "", text)
    return html.unescape(re.sub(r"\s+", " ", clean)).strip()


def find_hkbu_cmsd_image(herb: str) -> dict[str, str] | None:
    """Find a specimen image from HKBU's Chinese Medicinal Specimen Database."""
    params = {
        "qry": herb,
        "lang": "cht",
        "sort": "name_chi",
    }
    url = f"{HKBU_CMSD_BASE}/index.php?" + urllib.parse.urlencode(params)
    page = fetch_text(url)
    rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", page, flags=re.I | re.S)
    for row in rows:
        if "herb_id=" not in row or "<img" not in row:
            continue
        href_match = re.search(r'href="([^"]*detail\.php[^"]*herb_id=([^"&]+)[^"]*)"', row, flags=re.I)
        img_match = re.search(r'<img[^>]+src="([^"]+)"', row, flags=re.I)
        title_match = re.search(r'<a[^>]+style="color:\s*blue;?"[^>]*>(.*?)</a>', row, flags=re.I | re.S)
        if not href_match or not img_match:
            continue
        title = strip_html(title_match.group(1)) if title_match else herb
        image_url = urllib.parse.urljoin(f"{HKBU_CMSD_BASE}/", html.unescape(img_match.group(1)))
        page_url = urllib.parse.urljoin(f"{HKBU_CMSD_BASE}/", html.unescape(href_match.group(1)))
        if image_extension(image_url) == "svg":
            continue
        return {
            "source_url": image_url,
            "page_title": f"{title or herb}药材标本",
            "page_url": page_url,
            "source_site": HKBU_CMSD_SOURCE,
        }
    return None


def is_bad_title(title: str) -> bool:
    lowered = title.lower()
    return any(pattern in lowered for pattern in BAD_TITLE_PATTERNS)


def relevance_keywords(herb: str) -> set[str]:
    keywords = {herb}
    for alias in HERB_SEARCH_ALIASES.get(herb, []):
        cleaned = re.sub(r"\s+", " ", alias).strip()
        if not cleaned:
            continue
        keywords.add(cleaned)
        parts = [part for part in re.split(r"[\s,;()/-]+", cleaned) if len(part) >= 4]
        keywords.update(parts[:3])
    return {item.lower() for item in keywords if item}


def is_relevant_title(herb: str, query: str, title: str) -> bool:
    lowered_title = title.lower()
    if herb in title:
        return True
    query_terms = [
        item.lower()
        for item in re.split(r"[\s,;()/-]+", query)
        if len(item) >= 4 and item.lower() not in {"root", "seed", "bark", "fruit", "herb"}
    ]
    keywords = relevance_keywords(herb)
    return any(keyword in lowered_title for keyword in keywords) or any(
        term in lowered_title for term in query_terms
    )


def candidate_queries(herb: str) -> list[str]:
    values = [f"{herb} 中药材", f"{herb} 药材", f"{herb} 中药", herb]
    values.extend(HERB_SEARCH_ALIASES.get(herb, []))
    seen: set[str] = set()
    return [item for item in values if item and not (item in seen or seen.add(item))]


def find_title_image(domain: str, herb: str, title: str) -> dict[str, str] | None:
    params = {
        "action": "query",
        "titles": title,
        "prop": "pageimages|info",
        "piprop": "thumbnail|original",
        "pithumbsize": "900",
        "inprop": "url",
        "format": "json",
        "formatversion": "2",
    }
    url = f"https://{domain}/w/api.php?" + urllib.parse.urlencode(params)
    data = fetch_json(url)
    for page in data.get("query", {}).get("pages", []):
        page_title = page.get("title", "")
        if page.get("missing") or is_bad_title(page_title) or not is_relevant_title(herb, title, page_title):
            continue
        source = (page.get("thumbnail") or {}).get("source") or (page.get("original") or {}).get("source")
        if source and image_extension(source) != "svg":
            return {
                "source_url": source,
                "page_title": page.get("title", title),
                "page_url": page.get("fullurl", ""),
                "source_site": domain,
            }
    return None


def search_wikipedia_image(domain: str, herb: str, query: str) -> dict[str, str] | None:
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": "8",
        "prop": "pageimages|info",
        "piprop": "thumbnail|original",
        "pithumbsize": "900",
        "inprop": "url",
        "format": "json",
        "formatversion": "2",
    }
    url = f"https://{domain}/w/api.php?" + urllib.parse.urlencode(params)
    data = fetch_json(url)
    pages = data.get("query", {}).get("pages", [])
    for page in sorted(pages, key=lambda p: p.get("index", 999)):
        title = page.get("title", "")
        if is_bad_title(title) or not is_relevant_title(herb, query, title):
            continue
        source = (page.get("thumbnail") or {}).get("source") or (page.get("original") or {}).get("source")
        if source and image_extension(source) != "svg":
            return {
                "source_url": source,
                "page_title": title or query,
                "page_url": page.get("fullurl", ""),
                "source_site": domain,
            }
    return None


def search_commons_file_image(herb: str, query: str) -> dict[str, str] | None:
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": "6",
        "gsrlimit": "12",
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": "900",
        "format": "json",
        "formatversion": "2",
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    data = fetch_json(url)
    pages = data.get("query", {}).get("pages", [])
    for page in sorted(pages, key=lambda p: p.get("index", 999)):
        title = page.get("title", "")
        if is_bad_title(title) or not is_relevant_title(herb, query, title):
            continue
        info = (page.get("imageinfo") or [{}])[0]
        mime = info.get("mime", "")
        source = info.get("thumburl") or info.get("url")
        if not source or "svg" in mime or image_extension(source) == "svg":
            continue
        return {
            "source_url": source,
            "page_title": title.replace("File:", ""),
            "page_url": info.get("descriptionurl", ""),
            "source_site": "commons.wikimedia.org",
        }
    return None


def find_wikimedia_image(herb: str, *, source_mode: str = "all") -> dict[str, str] | None:
    if source_mode != "wikimedia":
        try:
            hkbu = find_hkbu_cmsd_image(herb)
        except Exception:
            hkbu = None
        if hkbu or source_mode == "hkbu":
            return hkbu

    if herb in MANUAL_IMAGE_SOURCES:
        return dict(MANUAL_IMAGE_SOURCES[herb])

    for query in candidate_queries(herb):
        for domain in ("zh.wikipedia.org", "en.wikipedia.org"):
            try:
                exact = find_title_image(domain, herb, query)
                if exact:
                    return exact
            except Exception:
                pass

        for finder in (
            lambda q: search_wikipedia_image("zh.wikipedia.org", herb, q),
            lambda q: search_wikipedia_image("en.wikipedia.org", herb, q),
            lambda q: search_commons_file_image(herb, q),
        ):
            try:
                found = finder(query)
            except Exception:
                found = None
            if found:
                return found
    return None


def image_extension(url: str, content_type: str = "") -> str:
    if content_type:
        guessed = mimetypes.guess_extension(content_type.split(";")[0].strip())
        if guessed in (".jpg", ".jpeg", ".png", ".webp"):
            return guessed.lstrip(".").replace("jpeg", "jpg")

    path = urllib.parse.urlparse(url).path.lower()
    match = re.search(r"\.(jpg|jpeg|png|webp)(?:/|$)", path)
    if not match:
        return "jpg"
    return match.group(1).replace("jpeg", "jpg")


def download_image(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=35) as response:
        content_type = response.headers.get("Content-Type", "")
        data = response.read()
    if len(data) < 2048 or data.lstrip().startswith(b"<"):
        raise ValueError("downloaded content is not a usable raster image")
    return data, image_extension(url, content_type)


def load_manifest() -> dict[str, dict[str, Any]]:
    if not MANIFEST_PATH.exists():
        return {}
    try:
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def manifest_image_exists(info: dict[str, Any]) -> bool:
    image_url = info.get("image_url", "")
    return bool(image_url and (PROJECT_ROOT / image_url.lstrip("/")).exists())


def get_herb_names() -> list[str]:
    database.init_database(explanations=traditional_chinese_medicine)
    with database.get_connection() as conn:
        rows = conn.execute(
            "SELECT name FROM entities WHERE entity_type = ? ORDER BY name",
            ("中药",),
        ).fetchall()
    return [row["name"] for row in rows]


def remove_old_named_files(herb: str, keep: Path) -> None:
    for candidate in IMAGE_DIR.glob(f"{herb}.*"):
        if candidate.resolve() != keep.resolve() and candidate.is_file():
            candidate.unlink()


def save_manifest(manifest: dict[str, dict[str, Any]]) -> None:
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true", help="redownload images that already exist")
    parser.add_argument("--limit", type=int, default=0, help="maximum number of newly downloaded images")
    parser.add_argument("--sleep", type=float, default=0.4, help="delay between downloads")
    parser.add_argument(
        "--source",
        choices=["all", "hkbu", "wikimedia"],
        default="all",
        help="image source priority; hkbu avoids slow fallback searches",
    )
    args = parser.parse_args()

    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    herb_names = get_herb_names()

    downloaded = 0
    for index, herb in enumerate(herb_names, start=1):
        if not args.refresh and herb in manifest and manifest_image_exists(manifest[herb]):
            print(f"[{index}/{len(herb_names)}] skip {herb}", flush=True)
            continue
        if args.limit and downloaded >= args.limit:
            break

        info = find_wikimedia_image(herb, source_mode=args.source)
        if not info:
            print(f"[{index}/{len(herb_names)}] not found {herb}", flush=True)
            continue

        try:
            data, ext = download_image(info["source_url"])
        except Exception as exc:
            print(f"[{index}/{len(herb_names)}] failed {herb}: {exc}", flush=True)
            continue

        dest = IMAGE_DIR / herb_filename(herb, ext)
        remove_old_named_files(herb, dest)
        dest.write_bytes(data)
        manifest[herb] = {
            "image_url": f"/static/images/herbs/{dest.name}",
            "source_url": info["source_url"],
            "page_title": info.get("page_title", herb),
            "page_url": info.get("page_url", ""),
            "source_site": info.get("source_site", ""),
        }
        save_manifest(manifest)
        downloaded += 1
        print(f"[{index}/{len(herb_names)}] saved {herb} -> {dest.name} ({info.get('page_title', '')})", flush=True)
        time.sleep(args.sleep)

    print(f"done: {len(manifest)} images in manifest, {downloaded} downloaded", flush=True)


if __name__ == "__main__":
    main()
