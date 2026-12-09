"""Original hardscape design catalogue. Dimensions are game-art design values in mm."""
from itertools import product


FAMILIES = {
    "motif": ("花砖", ["莲瓣团花", "八角星芒", "双环钱纹", "风车叶", "重瓣海棠", "叠菱绶带", "扇贝鱼鳞"],
              ["场心", "斜排嵌芯", "直边", "阳角"], 320),
    "paver": ("地砖", ["十字方格", "半砖跑缝", "三分之一错缝", "席纹双拼", "直角人字", "斜铺菱格", "六角蜂巢", "宽窄交替条铺"],
              ["烧结陶土", "细骨料混凝土", "锯切砂岩", "火烧玄武岩"], 960),
    "tactile": ("盲道", ["三条连续导向肋", "四条断续导向肋", "五条窄导向肋", "方阵提示圆点", "错列提示圆点"],
                ["一体压制混凝土", "石材整雕", "金属嵌条嵌钉", "模压烧结陶"], 300),
    "gravel": ("沙砾", ["压实细砂", "棱角碎砾", "石屑级配", "水洗圆砾", "胶结露骨料"],
               ["均匀细铺", "粗细混铺", "粒簇散置", "分带过渡"], 280),
    "pebble": ("鹅卵石路", ["顺向立铺", "曲流水纹", "人字交织", "中心团花", "扇鳞弧铺", "同心环带"],
               ["长卵密嵌", "扁石宽缝", "黑白嵌花", "小卵细拼"], 600),
    "stone": ("石板与透水铺面", ["冰裂拼石", "长短条板", "嵌角八边板", "宽缝透水小方石"],
               ["荔枝面花岗岩", "层理板岩", "细凿石灰岩", "露砂再生石"], 1000),
}
PREFIX = {"motif":"FL","paver":"PV","tactile":"TC","gravel":"GR","pebble":"PB","stone":"ST"}
FAMILY_NOTE = {
    "motif":"图案由通体色层分区，砖边与灰缝独立。",
    "paver":"按模数排砖，以铺缝和面层加工控制近景。",
    "tactile":"沿 V 轴布置导向肋；提示板使用圆点阵列。尺寸用于游戏材质试样。",
    "gravel":"按粒径、粒形和覆盖率铺设，基质从石粒间露出。",
    "pebble":"按纹样组织石粒长轴与配石，石间保留砂浆底。",
    "stone":"保持石板净边和接缝；宽缝组以细粒填充。",
}
def designs():
    for family,(label,patterns,finishes,repeat) in FAMILIES.items():
        for p,f in product(range(len(patterns)),range(len(finishes))):
            key=f"HS-{PREFIX[family]}-{1+p*len(finishes)+f:02}"
            yield {"id":key,"family":family,"group":label,"pattern":p,"finish":f,
                   "pattern_name":patterns[p],"finish_name":finishes[f],
                   "name":patterns[p]+" · "+finishes[f],
                   "period_mm":160 if family=="gravel" and p==0 else repeat,"note":FAMILY_NOTE[family]}
