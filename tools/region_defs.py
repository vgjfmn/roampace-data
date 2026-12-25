"""大國的分區與各語言名稱。語言順序見 LANGS；沒列出的語言用英文名。"""
LANGS = ['en', 'zh-Hant', 'zh-Hans', 'ja', 'ko', 'de', 'fr', 'es', 'th', 'vi', 'pt', 'id']
COUNTRY = {
 'japan': ('JP', ['Japan','日本','日本','日本','일본','Japan','Japon','Japón','ญี่ปุ่น','Nhật Bản','Japão','Jepang']),
 'germany': ('DE', ['Germany','德國','德国','ドイツ','독일','Deutschland','Allemagne','Alemania','เยอรมนี','Đức','Alemanha','Jerman']),
 'france': ('FR', ['France','法國','法国','フランス','프랑스','Frankreich','France','Francia','ฝรั่งเศส','Pháp','França','Prancis']),
 'spain': ('ES', ['Spain','西班牙','西班牙','スペイン','스페인','Spanien','Espagne','España','สเปน','Tây Ban Nha','Espanha','Spanyol']),
 'indonesia': ('ID', ['Indonesia','印尼','印度尼西亚','インドネシア','인도네시아','Indonesien','Indonésie','Indonesia','อินโดนีเซีย','Indonesia','Indonésia','Indonesia']),
 'brazil': ('BR', ['Brazil','巴西','巴西','ブラジル','브라질','Brasilien','Brésil','Brasil','บราซิล','Brasil','Brasil','Brasil']),
 'uk': ('GB', ['United Kingdom','英國','英国','イギリス','영국','Vereinigtes Königreich','Royaume-Uni','Reino Unido','สหราชอาณาจักร','Vương quốc Anh','Reino Unido','Britania Raya']),
 'usa': ('US', ['United States','美國','美国','アメリカ','미국','USA','États-Unis','Estados Unidos','สหรัฐอเมริกา','Hoa Kỳ','Estados Unidos','Amerika Serikat']),
}
# id: (en, 繁, 简, 日, 韓, 當地寫法的語言, 當地名稱, [行政區])
def _j(s): return s.split()
JP = {
 'hokkaido': ('Hokkaido','北海道','北海道','北海道','홋카이도',_j('Hokkaidō')),
 'tohoku': ('Tohoku','東北','东北','東北','도호쿠',_j('Aomori Iwate Miyagi Akita Yamagata Fukushima')),
 'kanto': ('Kanto (Tokyo)','關東（東京）','关东（东京）','関東（東京）','간토(도쿄)',_j('Ibaraki Tochigi Gunma Saitama Chiba Tokyo Kanagawa')),
 'chubu': ('Chubu (Nagoya)','中部（名古屋）','中部（名古屋）','中部（名古屋）','주부(나고야)',_j('Niigata Toyama Ishikawa Fukui Yamanashi Nagano Gifu Shizuoka Aichi')),
 'kansai': ('Kansai (Osaka, Kyoto)','關西（大阪、京都）','关西（大阪、京都）','関西（大阪・京都）','간사이(오사카, 교토)',_j('Mie Shiga Kyōto Ōsaka Hyōgo Nara Wakayama')),
 'chugoku': ('Chugoku (Hiroshima)','中國地方（廣島）','中国地方（广岛）','中国地方（広島）','주고쿠(히로시마)',_j('Tottori Shimane Okayama Hiroshima Yamaguchi')),
 'shikoku': ('Shikoku','四國','四国','四国','시코쿠',_j('Tokushima Kagawa Ehime Kōchi')),
 'kyushu': ('Kyushu (Fukuoka)','九州（福岡）','九州（福冈）','九州（福岡）','규슈(후쿠오카)',_j('Fukuoka Saga Nagasaki Kumamoto Ōita Miyazaki Kagoshima')),
 'okinawa': ('Okinawa','沖繩','冲绳','沖縄','오키나와',['Okinawa']),
}
UK = {
 'london': ('London','倫敦','伦敦','ロンドン','런던',['Greater London']),
 'south-east': ('South East England','東南英格蘭','东南英格兰','南東イングランド','잉글랜드 남동부',['South East']),
 'south-west': ('South West England','西南英格蘭','西南英格兰','南西イングランド','잉글랜드 남서부',['South West']),
 'east': ('East of England','東英格蘭','东英格兰','東イングランド','잉글랜드 동부',['East']),
 'east-midlands': ('East Midlands','東密德蘭','东米德兰兹','イースト・ミッドランズ','이스트미들랜즈',['East Midlands']),
 'west-midlands': ('West Midlands','西密德蘭','西米德兰兹','ウェスト・ミッドランズ','웨스트미들랜즈',['West Midlands']),
 'north-west': ('North West England','西北英格蘭','西北英格兰','北西イングランド','잉글랜드 북서부',['North West']),
 'north-east': ('North East England','東北英格蘭','东北英格兰','北東イングランド','잉글랜드 북동부',['North East']),
 'yorkshire': ('Yorkshire and the Humber','約克夏與亨伯','约克郡-亨伯','ヨークシャー・アンド・ザ・ハンバー','요크셔험버',['Yorkshire and the Humber']),
 'scotland': ('Scotland','蘇格蘭','苏格兰','スコットランド','스코틀랜드',['Scotland']),
 'wales': ('Wales','威爾斯','威尔士','ウェールズ','웨일스',['Wales']),
 'northern-ireland': ('Northern Ireland','北愛爾蘭','北爱尔兰','北アイルランド','북아일랜드',['Northern Ireland']),
}
FR = {
 'ile-de-france': ('Île-de-France (Paris)','法蘭西島（巴黎）','法兰西岛（巴黎）','イル＝ド＝フランス（パリ）','일드프랑스(파리)',['Île-de-France']),
 'auvergne-rhone-alpes': ('Auvergne-Rhône-Alpes (Lyon)','奧弗涅-隆-阿爾卑斯（里昂）','奥弗涅-罗讷-阿尔卑斯（里昂）','オーヴェルニュ＝ローヌ＝アルプ（リヨン）','오베르뉴론알프(리옹)',['Auvergne-Rhône-Alpes']),
 'provence-alpes-cote-dazur': ("Provence-Alpes-Côte d'Azur (Marseille, Nice)",'普羅旺斯-阿爾卑斯-蔚藍海岸（馬賽、尼斯）','普罗旺斯-阿尔卑斯-蓝色海岸（马赛、尼斯）','プロヴァンス＝アルプ＝コート・ダジュール','프로방스알프코트다쥐르',["Provence-Alpes-Côte-d'Azur"]),
 'occitanie': ('Occitanie (Toulouse)','奧克西塔尼（土魯斯）','奥克西塔尼（图卢兹）','オクシタニー（トゥールーズ）','옥시타니(툴루즈)',['Occitanie']),
 'nouvelle-aquitaine': ('Nouvelle-Aquitaine (Bordeaux)','新亞奎丹（波爾多）','新阿基坦（波尔多）','ヌーヴェル＝アキテーヌ（ボルドー）','누벨아키텐(보르도)',['Nouvelle-Aquitaine']),
 'grand-est': ('Grand Est (Strasbourg)','大東部（史特拉斯堡）','大东部（斯特拉斯堡）','グラン・テスト（ストラスブール）','그랑테스트(스트라스부르)',['Grand Est']),
 'hauts-de-france': ('Hauts-de-France (Lille)','上法蘭西（里爾）','上法兰西（里尔）','オー＝ド＝フランス（リール）','오드프랑스(릴)',['Hauts-de-France']),
 'normandie': ('Normandie','諾曼第','诺曼底','ノルマンディー','노르망디',['Normandie']),
 'bretagne': ('Bretagne','布列塔尼','布列塔尼','ブルターニュ','브르타뉴',['Bretagne']),
 'pays-de-la-loire': ('Pays de la Loire (Nantes)','羅亞爾河地區（南特）','卢瓦尔河地区（南特）','ペイ・ド・ラ・ロワール（ナント）','페이드라루아르(낭트)',['Pays de la Loire']),
 'centre-val-de-loire': ('Centre-Val de Loire','中央-羅亞爾河谷','中央-卢瓦尔河谷','サントル＝ヴァル・ド・ロワール','상트르발드루아르',['Centre-Val de Loire']),
 'bourgogne-franche-comte': ('Bourgogne-Franche-Comté','勃艮第-法蘭琪-康堤','勃艮第-弗朗什-孔泰','ブルゴーニュ＝フランシュ＝コンテ','부르고뉴프랑슈콩테',['Bourgogne-Franche-Comté']),
 'corse': ('Corse','科西嘉','科西嘉','コルシカ','코르시카',['Corse']),
}
ES = {
 'madrid': ('Madrid','馬德里','马德里','マドリード','마드리드',['Madrid']),
 'cataluna': ('Cataluña (Barcelona)','加泰隆尼亞（巴塞隆納）','加泰罗尼亚（巴塞罗那）','カタルーニャ（バルセロナ）','카탈루냐(바르셀로나)',['Cataluña']),
 'andalucia': ('Andalucía (Sevilla)','安達魯西亞（塞維亞）','安达卢西亚（塞维利亚）','アンダルシア（セビリア）','안달루시아(세비야)',['Andalucía','Ceuta','Melilla']),
 'valencia': ('Valencia','瓦倫西亞','巴伦西亚','バレンシア','발렌시아',['Valenciana']),
 'galicia': ('Galicia','加利西亞','加利西亚','ガリシア','갈리시아',['Galicia']),
 'pais-vasco': ('País Vasco (Bilbao)','巴斯克（畢爾包）','巴斯克（毕尔巴鄂）','バスク（ビルバオ）','바스크(빌바오)',['País Vasco']),
 'castilla-y-leon': ('Castilla y León','卡斯提亞-雷昂','卡斯蒂利亚-莱昂','カスティーリャ・イ・レオン','카스티야이레온',['Castilla y León']),
 'castilla-la-mancha': ('Castilla-La Mancha','卡斯提亞-拉曼查','卡斯蒂利亚-拉曼恰','カスティーリャ＝ラ・マンチャ','카스티야라만차',['Castilla-La Mancha']),
 'aragon': ('Aragón (Zaragoza)','亞拉岡（薩拉戈薩）','阿拉贡（萨拉戈萨）','アラゴン（サラゴサ）','아라곤(사라고사)',['Aragón']),
 'extremadura': ('Extremadura','埃斯特雷馬杜拉','埃斯特雷马杜拉','エストレマドゥーラ','에스트레마두라',['Extremadura']),
 'murcia': ('Murcia','莫夕亞','穆尔西亚','ムルシア','무르시아',['Murcia']),
 'asturias-cantabria': ('Asturias, Cantabria','阿斯圖里亞斯、坎塔布里亞','阿斯图里亚斯、坎塔布里亚','アストゥリアス・カンタブリア','아스투리아스, 칸타브리아',['Asturias','Cantabria']),
 'navarra-rioja': ('Navarra, La Rioja','納瓦拉、拉里奧哈','纳瓦拉、拉里奥哈','ナバラ・ラ・リオハ','나바라, 라리오하',['Foral de Navarra','La Rioja']),
 'baleares': ('Islas Baleares (Mallorca)','巴利阿里群島（馬約卡）','巴利阿里群岛（马略卡）','バレアレス諸島（マヨルカ）','발레아레스 제도(마요르카)',['Islas Baleares']),
 'canarias': ('Islas Canarias','加那利群島','加那利群岛','カナリア諸島','카나리아 제도',['Canary Is.']),
}
ID = {
 'java': ('Java (Jakarta)','爪哇（雅加達）','爪哇（雅加达）','ジャワ（ジャカルタ）','자와(자카르타)',['Jawa Timur','Jawa Tengah','Jawa Barat','Jakarta Raya','Banten','Yogyakarta']),
 'bali-nusa-tenggara': ('Bali, Nusa Tenggara','峇里島、努沙登加拉','巴厘岛、努沙登加拉','バリ・ヌサトゥンガラ','발리, 누사텡가라',['Bali','Nusa Tenggara Barat','Nusa Tenggara Timur']),
 'sumatra': ('Sumatra','蘇門答臘','苏门答腊','スマトラ','수마트라',['Kepulauan Riau','Riau','Jambi','Sumatera Selatan','Lampung','Bengkulu','Sumatera Barat','Sumatera Utara','Aceh','Bangka-Belitung']),
 'kalimantan': ('Kalimantan','加里曼丹','加里曼丹','カリマンタン','칼리만탄',['Kalimantan Timur','Kalimantan Barat','Kalimantan Tengah','Kalimantan Selatan']),
 'sulawesi': ('Sulawesi','蘇拉威西','苏拉威西','スラウェシ','술라웨시',['Sulawesi Selatan','Sulawesi Tenggara','Sulawesi Tengah','Gorontalo','Sulawesi Utara','Sulawesi Barat']),
 'maluku-papua': ('Maluku, Papua','馬魯古、巴布亞','马鲁古、巴布亚','マルク・パプア','말루쿠, 파푸아',['Papua','Maluku','Papua Barat','Maluku Utara']),
}
BR = {
 'sao-paulo': ('São Paulo','聖保羅','圣保罗','サンパウロ','상파울루',['São Paulo']),
 'rio-espirito-santo': ('Rio de Janeiro, Espírito Santo','里約熱內盧、聖埃斯皮里圖','里约热内卢、圣埃斯皮里图','リオデジャネイロ・エスピリトサント','리우데자네이루, 이스피리투산투',['Rio de Janeiro','Espírito Santo']),
 'minas-gerais': ('Minas Gerais','米納斯吉拉斯','米纳斯吉拉斯','ミナスジェライス','미나스제라이스',['Minas Gerais']),
 'parana': ('Paraná (Curitiba)','巴拉那（庫里奇巴）','巴拉那（库里蒂巴）','パラナ（クリチバ）','파라나(쿠리치바)',['Paraná']),
 'santa-catarina': ('Santa Catarina','聖卡塔琳娜','圣卡塔琳娜','サンタカタリーナ','산타카타리나',['Santa Catarina']),
 'rio-grande-do-sul': ('Rio Grande do Sul','南大河','南里奥格兰德','リオグランデ・ド・スル','히우그란지두술',['Rio Grande do Sul']),
 'centro-oeste': ('Centro-Oeste (Brasília)','中西部（巴西利亞）','中西部（巴西利亚）','中西部（ブラジリア）','중서부(브라질리아)',['Goiás','Distrito Federal','Mato Grosso','Mato Grosso do Sul']),
 'nordeste': ('Nordeste (Salvador, Recife)','東北部（薩爾瓦多、雷西非）','东北部（萨尔瓦多、累西腓）','北東部（サルヴァドール、レシフェ）','북동부(사우바도르, 헤시피)',['Maranhão','Piauí','Ceará','Rio Grande do Norte','Paraíba','Pernambuco','Alagoas','Sergipe','Bahia']),
 'norte': ('Norte (Manaus, Belém)','北部（瑪瑙斯、貝倫）','北部（马瑙斯、贝伦）','北部（マナウス、ベレン）','북부(마나우스, 벨렝)',['Roraima','Pará','Acre','Amapá','Amazonas','Rondônia','Tocantins']),
}
MANUAL = {'japan': JP, 'uk': UK, 'france': FR, 'spain': ES, 'indonesia': ID, 'brazil': BR}
US_PARTS = {'us-northeast': 'Northeast', 'us-midwest': 'Midwest', 'us-west': 'West', 'us-south': 'South'}
