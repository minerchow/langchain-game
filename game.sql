/*
 Navicat Premium Dump SQL

 Source Server         : localhost
 Source Server Type    : MySQL
 Source Server Version : 80012 (8.0.12)
 Source Host           : localhost:3306
 Source Schema         : game

 Target Server Type    : MySQL
 Target Server Version : 80012 (8.0.12)
 File Encoding         : 65001

 Date: 12/12/2026 21:54:08
*/

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- Table structure for alembic_version
-- ----------------------------
DROP TABLE IF EXISTS `alembic_version`;
CREATE TABLE `alembic_version`  (
  `version_num` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  PRIMARY KEY (`version_num`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of alembic_version
-- ----------------------------
INSERT INTO `alembic_version` VALUES ('f4a1c6d2e8b3');

-- ----------------------------
-- Table structure for article
-- ----------------------------
DROP TABLE IF EXISTS `article`;
CREATE TABLE `article`  (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `title` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `content` text CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `user_id` int(11) NULL DEFAULT NULL,
  `is_deleted` tinyint(1) NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ix_article_user_id`(`user_id`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 6 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of article
-- ----------------------------
INSERT INTO `article` VALUES (1, 'aaa5', 'dd4', '2026-05-04 15:54:50', '2026-07-12 10:20:26', 1, 0);
INSERT INTO `article` VALUES (2, 'aaa4', 'xx2', '2026-05-04 15:55:27', '2026-05-04 17:29:23', 1, 0);
INSERT INTO `article` VALUES (3, 'aa11', 'xx2222', '2026-05-04 17:41:07', '2026-05-04 17:41:07', 1, 0);
INSERT INTO `article` VALUES (4, '文111', '文章内容22', '2026-09-08 02:12:36', '2026-09-08 02:17:13', 2, 0);
INSERT INTO `article` VALUES (5, 'admin-edit', 'x', '2026-10-04 07:07:46', '2026-10-04 07:07:47', 6, 1);

-- ----------------------------
-- Table structure for banner
-- ----------------------------
DROP TABLE IF EXISTS `banner`;
CREATE TABLE `banner`  (
  `banner_id` int(11) NOT NULL AUTO_INCREMENT COMMENT '轮播图ID',
  `title` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL COMMENT '标题',
  `subtitle` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '副标题',
  `tag` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '标签角标文字',
  `image` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '轮播图片URL(/profile/upload/..)',
  `bg_color` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '回退背景色(图片缺失时, 如 #fff3e8)',
  `fg_color` varchar(10) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '回退前景色(标签/按钮色, 如 #07c2a)',
  `link_text` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '按钮文字',
  `link_url` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '跳转地址(站内路由)',
  `status` int(11) NOT NULL DEFAULT 0 COMMENT '状态(0启用 1停用)',
  `banner_sort` int(11) NOT NULL DEFAULT 0 COMMENT '排序(小的在前)',
  `created_at` datetime NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`banner_id`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 10 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_bin COMMENT = '首页轮播图' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of banner
-- ----------------------------
INSERT INTO `banner` VALUES (5, '新手礼包限时领1', '注册即领 3 小时免费陪玩体验', 'NEW', '/uploads/202611/b167771ce8f0471eb706393406c3c564.png', '#fff3e8', '#07c2a5', '立即领取', '/home', 0, 1, '2026-11-22 05:38:57', '2026-11-22 06:35:25');
INSERT INTO `banner` VALUES (6, '周末开黑季', '热门游戏 5 折起，约伴更划算', 'HOT', '/uploads/202611/caacb58fd2554ed4b99dc88d42aa0084.jpg', '#e6f4ff', '#1677ff', '查看活动', '/home', 0, 2, '2026-11-22 05:38:57', '2026-11-22 06:35:35');

-- ----------------------------
-- Table structure for booking
-- ----------------------------
DROP TABLE IF EXISTS `booking`;
CREATE TABLE `booking`  (
  `booking_id` int(11) NOT NULL AUTO_INCREMENT,
  `booking_no` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `user_id` int(11) NOT NULL,
  `companion_id` int(11) NOT NULL,
  `service_id` int(11) NOT NULL,
  `service_name` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `price` int(11) NOT NULL,
  `hours` int(11) NOT NULL,
  `total_amount` int(11) NOT NULL,
  `booking_date` date NOT NULL,
  `start_time` time NOT NULL,
  `status` int(11) NOT NULL,
  `cancel_reason` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `remark` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`booking_id`) USING BTREE,
  UNIQUE INDEX `uq_booking_booking_no`(`booking_no`) USING BTREE,
  INDEX `ix_booking_user_id`(`user_id`) USING BTREE,
  INDEX `ix_booking_companion_id`(`companion_id`) USING BTREE,
  INDEX `ix_booking_companion_date`(`companion_id`, `booking_date`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 27 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of booking
-- ----------------------------
INSERT INTO `booking` VALUES (16, 'BK202611260255137223', 8, 1, 21, '英雄联盟-大乱斗娱乐', 32, 1, 32, '2026-11-28', '10:00:00', 3, '自测取消', 'order test', '2026-11-26 02:55:13', '2026-11-26 02:57:46');
INSERT INTO `booking` VALUES (15, 'BK202611240754029865', 2, 1, 22, '王者荣耀-星耀包C上分', 35, 1, 35, '2026-11-24', '22:00:00', 0, NULL, NULL, '2026-11-24 07:54:03', '2026-11-24 07:54:03');
INSERT INTO `booking` VALUES (7, 'BK202611240555165390', 2, 1, 21, '英雄联盟-大乱斗娱乐', 32, 1, 32, '2026-11-24', '14:00:00', 1, NULL, NULL, '2026-11-24 05:55:16', '2026-11-24 06:37:03');
INSERT INTO `booking` VALUES (14, 'BK202611240704499223', 2, 2, 32, '云顶之弈-阵容教学', 28, 1, 28, '2026-11-24', '16:00:00', 0, NULL, NULL, '2026-11-24 07:04:50', '2026-11-24 07:04:50');
INSERT INTO `booking` VALUES (17, 'BK202611260313273927', 2, 4, 28, '原神-深渊满星代打', 45, 1, 45, '2026-11-26', '12:00:00', 1, NULL, NULL, '2026-11-26 03:13:27', '2026-11-26 03:13:45');
INSERT INTO `booking` VALUES (18, 'BK202611260349433913', 8, 1, 21, '英雄联盟-大乱斗娱乐', 32, 1, 32, '2026-11-29', '14:00:00', 3, '前台退款联动测试', 'pay flow test', '2026-11-26 03:49:44', '2026-11-26 03:49:44');
INSERT INTO `booking` VALUES (19, 'BK202611260643447678', 2, 4, 28, '原神-深渊满星代打', 45, 1, 45, '2026-11-26', '16:00:00', 1, NULL, NULL, '2026-11-26 06:43:45', '2026-11-26 06:44:07');
INSERT INTO `booking` VALUES (20, 'BK202611260649494851', 2, 3, 30, '永劫无间-单排修罗陪', 50, 1, 50, '2026-11-26', '16:00:00', 0, NULL, NULL, '2026-11-26 06:49:50', '2026-11-26 06:49:50');
INSERT INTO `booking` VALUES (21, 'BK202611260655267343', 8, 2, 32, '云顶之弈-阵容教学', 28, 1, 28, '2026-11-30', '16:00:00', 3, NULL, 'concurrency test', '2026-11-26 06:55:27', '2026-11-26 20:54:16');
INSERT INTO `booking` VALUES (22, 'BK202611260707397534', 8, 1, 21, '英雄联盟-大乱斗娱乐', 32, 1, 32, '2026-12-01', '10:00:00', 3, '订单关闭联动取消: 关闭订单释放时段测试', 'beijing time test', '2026-11-26 15:07:39', '2026-11-26 15:14:59');
INSERT INTO `booking` VALUES (23, 'BK202611260711543994', 2, 3, 30, '永劫无间-单排修罗陪', 50, 1, 50, '2026-11-26', '18:00:00', 0, NULL, NULL, '2026-11-26 15:11:54', '2026-11-26 15:11:54');
INSERT INTO `booking` VALUES (24, 'BK202611260715568009', 2, 3, 30, '永劫无间-单排修罗陪', 50, 1, 50, '2026-11-26', '19:00:00', 3, '订单关闭联动取消: 1', NULL, '2026-11-26 15:15:56', '2026-11-26 15:16:11');
INSERT INTO `booking` VALUES (25, 'BK202611260733020091', 2, 3, 30, '永劫无间-单排修罗陪', 50, 1, 50, '2026-11-26', '19:00:00', 3, '1', NULL, '2026-11-26 15:33:03', '2026-11-26 15:34:18');
INSERT INTO `booking` VALUES (26, 'BK202611260745030692', 2, 1, 21, '英雄联盟-大乱斗娱乐', 32, 1, 32, '2026-12-02', '15:00:00', 3, '订单关闭联动取消: 本人取消支付测试', 'self close test', '2026-11-26 15:45:04', '2026-11-26 15:45:04');

-- ----------------------------
-- Table structure for companion
-- ----------------------------
DROP TABLE IF EXISTS `companion`;
CREATE TABLE `companion`  (
  `companion_id` int(11) NOT NULL AUTO_INCREMENT COMMENT '陪玩师ID',
  `user_id` int(11) NULL DEFAULT NULL COMMENT '关联用户ID(user表)',
  `nick_name` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL COMMENT '昵称',
  `gender` int(11) NOT NULL DEFAULT 0 COMMENT '性别(0男 1女)',
  `age` int(11) NULL DEFAULT NULL COMMENT '年龄',
  `city` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '城市',
  `avatar` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '头像URL',
  `voice` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '声线',
  `price` int(11) NULL DEFAULT NULL COMMENT '起步价(元/小时)',
  `intro` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '个人简介',
  `tags` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '标签(逗号分隔)',
  `certified` int(11) NOT NULL DEFAULT 0 COMMENT '认证状态(0未认证 1已认证)',
  `status` int(11) NOT NULL DEFAULT 0 COMMENT '状态(0启用 1停用)',
  `main_game_id` int(11) NULL DEFAULT NULL COMMENT '主游戏ID(game_category)',
  `main_rank` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '主游戏段位',
  `created_at` datetime NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`companion_id`) USING BTREE,
  UNIQUE INDEX `uk_nick_name`(`nick_name` ASC) USING BTREE,
  INDEX `idx_user_id`(`user_id` ASC) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 52 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_bin COMMENT = '陪玩师表' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of companion
-- ----------------------------
INSERT INTO `companion` VALUES (1, 1, '小鹿鹿', 1, 21, '上海', '/uploads/202611/avatar-xiaolulu.svg', '甜妹音', 30, '王者荣耀巅峰赛2100分小姐姐，声音甜、会带飞，偶尔唱歌助兴～', '王者荣耀,吃鸡,声音甜,会唱歌', 1, 0, 32, '王者荣耀-荣耀王者50星', '2026-11-21 17:52:48', '2026-11-22 12:59:45');
INSERT INTO `companion` VALUES (2, 2, '大司马', 0, 32, '武汉', '/uploads/202611/avatar-dashima.svg', '憨厚大叔音', 25, '云顶之弈王者段位，金铲铲宗师，教你运营和阵容理解，边玩边讲笑点足。', '云顶之弈,金铲铲,搞笑,教学', 1, 0, 35, '云顶之弈-最强王者', '2026-11-21 17:52:48', '2026-11-22 12:59:45');
INSERT INTO `companion` VALUES (3, 3, '夜雨声烦', 0, 24, '成都', '/uploads/202611/avatar-yeyu.svg', '沉稳青年音', 45, '永劫无间修罗段位，技术流带飞，连招教学包教包会。', '永劫无间,动作游戏,技术流', 0, 0, 33, '永劫无间-修罗', '2026-11-21 17:52:48', '2026-11-22 12:59:45');
INSERT INTO `companion` VALUES (4, 4, '桃桃乌龙', 1, 19, '杭州', '/uploads/202611/avatar-taotao.svg', '软萌萝莉音', 40, '原神深渊满星，崩铁混沌回忆满星，可陪玩陪聊，氛围轻松不尬。', '原神,崩铁,陪聊,二次元', 1, 0, 31, '原神-深渊36星', '2026-11-21 17:52:48', '2026-11-22 12:59:45');
INSERT INTO `companion` VALUES (5, 5, '老K', 0, 28, '北京', '/uploads/202611/avatar-laok.svg', '低沉磁性', 50, '格斗游戏十年老玩家，街霸6大师段位，从基础立回教到高端对局。', '格斗,街霸,铁拳', 0, 1, 43, '街霸6-大师', '2026-11-21 17:52:48', '2026-11-22 12:59:45');
INSERT INTO `companion` VALUES (41, NULL, '小舟陪玩', 1, 22, '深圳', NULL, '温柔御姐音', 35, '端到端测试创建的陪玩师', '声音甜,会唱歌', 1, 0, 31, '王者50星', '2026-11-22 01:50:16', '2026-11-22 01:50:16');
INSERT INTO `companion` VALUES (42, NULL, 'AD阿斯顿', 0, 20, '上海', NULL, 'aa', 20, NULL, '枪战', 1, 0, 37, '1', '2026-11-22 02:05:46', '2026-11-22 02:05:46');

-- ----------------------------
-- Table structure for companion_game
-- ----------------------------
DROP TABLE IF EXISTS `companion_game`;
CREATE TABLE `companion_game`  (
  `companion_id` int(11) NOT NULL COMMENT '陪玩师ID',
  `game_id` int(11) NOT NULL COMMENT '游戏ID(game_category)',
  `game_rank` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '段位',
  PRIMARY KEY (`companion_id`, `game_id`) USING BTREE,
  INDEX `idx_game_id`(`game_id` ASC) USING BTREE
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_bin COMMENT = '陪玩师游戏关联' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of companion_game
-- ----------------------------
INSERT INTO `companion_game` VALUES (1, 32, '王者荣耀-荣耀王者50星');
INSERT INTO `companion_game` VALUES (1, 38, 'QQ飞车-竞速传说');
INSERT INTO `companion_game` VALUES (1, 40, '蛋仔派对-巅峰凤凰蛋');
INSERT INTO `companion_game` VALUES (2, 35, '云顶之弈-最强王者');
INSERT INTO `companion_game` VALUES (2, 41, '炉石传说-传说');
INSERT INTO `companion_game` VALUES (3, 33, '永劫无间-修罗');
INSERT INTO `companion_game` VALUES (3, 43, '街霸6-钻石');
INSERT INTO `companion_game` VALUES (4, 31, '原神-深渊36星');
INSERT INTO `companion_game` VALUES (4, 47, '崩坏:星穹铁道-混沌回忆满星');
INSERT INTO `companion_game` VALUES (5, 43, '街霸6-大师');
INSERT INTO `companion_game` VALUES (5, 44, '艾尔登法环-全Boss通关');
INSERT INTO `companion_game` VALUES (41, 31, '王者50星');
INSERT INTO `companion_game` VALUES (42, 34, '2');
INSERT INTO `companion_game` VALUES (42, 37, '1');

-- ----------------------------
-- Table structure for companion_service
-- ----------------------------
DROP TABLE IF EXISTS `companion_service`;
CREATE TABLE `companion_service`  (
  `companion_id` int(11) NOT NULL COMMENT '陪玩师ID',
  `service_id` int(11) NOT NULL COMMENT '服务项目ID(service_item)',
  `price` int(11) NOT NULL DEFAULT 0 COMMENT '该服务价格(元/小时)',
  `description` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '该服务说明',
  PRIMARY KEY (`companion_id`, `service_id`) USING BTREE,
  INDEX `idx_service_id`(`service_id` ASC) USING BTREE
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_bin COMMENT = '陪玩师服务关联' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of companion_service
-- ----------------------------
INSERT INTO `companion_service` VALUES (1, 21, 32, '大乱斗娱乐陪玩，轻松愉快');
INSERT INTO `companion_service` VALUES (1, 22, 35, '星耀-王者段位包C上分，可连麦教学');
INSERT INTO `companion_service` VALUES (2, 32, 28, '云顶阵容运营教学，讲透D牌节奏');
INSERT INTO `companion_service` VALUES (2, 36, 26, '金铲铲双排上分');
INSERT INTO `companion_service` VALUES (3, 30, 50, '永劫单排修罗陪练，含连招教学');
INSERT INTO `companion_service` VALUES (4, 28, 45, '深渊满星代打，12层保满星');
INSERT INTO `companion_service` VALUES (4, 29, 42, '地图探索度代肝，宝箱全收集');
INSERT INTO `companion_service` VALUES (4, 34, 40, '蛋仔派对娱乐闯关陪玩');
INSERT INTO `companion_service` VALUES (5, 26, 55, 'CSGO完美平台冲分，B+以上段位');
INSERT INTO `companion_service` VALUES (41, 20, 25, '测试服务说明');
INSERT INTO `companion_service` VALUES (42, 25, 20, '11');

-- ----------------------------
-- Table structure for game_category
-- ----------------------------
DROP TABLE IF EXISTS `game_category`;
CREATE TABLE `game_category`  (
  `game_id` int(11) NOT NULL AUTO_INCREMENT COMMENT '游戏ID',
  `game_name` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL COMMENT '游戏名称',
  `image` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '游戏图片URL',
  `tags` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '标签(逗号分隔)',
  `description` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '描述',
  `status` int(11) NOT NULL DEFAULT 0 COMMENT '状态(0启用 1停用)',
  `game_sort` int(11) NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at` datetime NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`game_id`) USING BTREE,
  UNIQUE INDEX `uk_game_name`(`game_name` ASC) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 59 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_bin COMMENT = '游戏分类' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of game_category
-- ----------------------------
INSERT INTO `game_category` VALUES (31, '角色扮演', 'https://example.com/images/rpg.jpg', 'RPG,剧情,养成', '以故事情节和角色成长为核心的游戏类型2', 0, 1, '2026-11-19 22:01:39', '2026-11-20 14:09:12');
INSERT INTO `game_category` VALUES (32, '射击', 'https://example.com/images/fps.jpg', 'FPS,TPS,枪战', '包含第一人称或第三人称射击元素的游戏', 0, 2, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (33, '动作', 'https://example.com/images/action.jpg', '动作,连招,硬核', '强调玩家反应速度和操作技巧的游戏', 0, 3, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (34, '冒险', 'https://example.com/images/adventure.jpg', '探险,解谜,探索', '注重探索未知世界和解开谜题的游戏', 0, 4, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (35, '策略', 'https://example.com/images/strategy.jpg', 'SLG,RTS,战术', '需要玩家进行思考和规划以取得胜利的游戏', 0, 5, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (36, '模拟经营', 'https://example.com/images/sim.jpg', '经营,建造,种田', '模拟现实生活或特定经营场景的游戏', 1, 6, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (37, '体育竞技', 'https://example.com/images/sports.jpg', '体育,足球,篮球', '以现实体育运动为题材的竞技游戏', 0, 7, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (38, '竞速赛车', 'https://example.com/images/racing.jpg', '赛车,竞速,漂移', '驾驶各类车辆进行速度比拼的游戏', 0, 8, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (39, '益智解谜', 'https://example.com/images/puzzle.jpg', '烧脑,解谜,逻辑', '锻炼脑力和逻辑思维的休闲游戏', 0, 9, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (40, '休闲消除', 'https://example.com/images/casual.jpg', '三消,休闲,放松', '玩法简单轻松，适合碎片时间游玩的游戏', 0, 10, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (41, '卡牌对战', 'https://example.com/images/card.jpg', 'TCG,CCG,抽卡', '收集卡牌并组建卡组进行对战的游戏', 0, 11, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (42, '音乐节奏', 'https://example.com/images/music.jpg', '音游,节奏,二次元', '跟随音乐节拍进行操作的节奏类游戏', 0, 12, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (43, '格斗', 'https://example.com/images/fighting.jpg', 'FTG,街机,连击', '双方玩家进行1v1近战对决的游戏', 0, 13, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (44, '沙盒', 'https://example.com/images/sandbox.jpg', '高自由度,创造,生存', '提供极高自由度，允许玩家自由创造的玩法', 0, 14, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (45, '生存', 'https://example.com/images/survival.jpg', '末日,建造,收集', '在恶劣环境下收集资源并努力存活下去', 1, 15, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (46, '恐怖惊悚', 'https://example.com/images/horror.jpg', '恐怖,解谜,跳跃', '包含惊悚元素和恐怖氛围的游戏', 0, 16, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (47, '二次元', 'https://example.com/images/acg.jpg', '动漫,画风,抽卡', '以日系动漫风格为主视觉的游戏', 0, 17, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (48, '科幻', 'https://example.com/images/scifi.jpg', '机甲,太空,未来', '以未来科技、太空探索为背景的游戏', 0, 18, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (49, '武侠', 'https://example.com/images/wuxia.jpg', '江湖,国风,动作', '以中国武侠文化为背景的角色扮演游戏', 0, 19, '2026-11-19 22:01:39', '2026-11-19 22:01:39');
INSERT INTO `game_category` VALUES (50, '仙侠', 'https://example.com/images/xianxia.jpg', '修仙,古风,飞升', '以中国古典神话和修仙为题材的游戏', 0, 20, '2026-11-19 22:01:39', '2026-11-19 22:01:39');

-- ----------------------------
-- Table structure for kb_documents
-- ----------------------------
DROP TABLE IF EXISTS `kb_documents`;
CREATE TABLE `kb_documents`  (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `original_name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '原始文件名',
  `disk_name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '磁盘文件名',
  `rel_path` varchar(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '相对 data/kb 的路径',
  `size` int(11) NOT NULL COMMENT '字节数',
  `ext` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL COMMENT '扩展名',
  `category` varchar(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NOT NULL DEFAULT 'game' COMMENT '资料分类：game 游戏资料 / companion 陪玩师资料',
  `ingested` tinyint(1) NOT NULL COMMENT '是否已写入共享向量库',
  `created_at` datetime NULL DEFAULT NULL,
  `updated_at` datetime NULL DEFAULT NULL,
  `ingest_error` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci NULL DEFAULT NULL COMMENT '最近一次入库失败的原因；入库中或成功时为空',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `uq_kb_documents_original_name`(`original_name`(191)) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 5 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_0900_ai_ci COMMENT = '知识库文档' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of kb_documents
-- ----------------------------
INSERT INTO `kb_documents` VALUES (2, '陪玩师资料.md', '74d3ee9267f34dc69c2c12c349a3651b.md', '74d3ee9267f34dc69c2c12c349a3651b.md', 1998, '.md', 'companion', 1, '2026-12-10 23:00:45', '2026-12-10 23:00:48', NULL);
INSERT INTO `kb_documents` VALUES (4, '游戏资料.md', 'c875e4b6212840ee817ae3dd30cde304.md', 'c875e4b6212840ee817ae3dd30cde304.md', 1969, '.md', 'game', 1, '2026-12-12 15:09:45', '2026-12-12 15:09:46', NULL);

-- ----------------------------
-- Table structure for menu
-- ----------------------------
DROP TABLE IF EXISTS `menu`;
CREATE TABLE `menu`  (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `parent_id` int(11) NULL DEFAULT NULL,
  `name` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `path` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `icon` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `sort_order` int(11) NOT NULL,
  `is_visible` tinyint(1) NOT NULL,
  `permission_id` int(11) NULL DEFAULT NULL,
  `is_deleted` tinyint(1) NOT NULL,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ix_menu_parent_id`(`parent_id`) USING BTREE,
  INDEX `ix_menu_path`(`path`) USING BTREE,
  INDEX `ix_menu_permission_id`(`permission_id`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 16 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of menu
-- ----------------------------
INSERT INTO `menu` VALUES (1, NULL, '首页', '/home', NULL, 1, 1, NULL, 0, '2026-11-19 13:43:58', '2026-11-19 13:43:58');
INSERT INTO `menu` VALUES (2, NULL, '用户管理', '/home/user', NULL, 2, 1, NULL, 0, '2026-11-19 13:43:58', '2026-11-19 13:43:58');
INSERT INTO `menu` VALUES (3, 2, '用户列表', '/home/user/list', NULL, 1, 1, 7, 0, '2026-11-19 13:43:58', '2026-11-19 13:43:58');
INSERT INTO `menu` VALUES (4, NULL, '系统管理', '/home/system', NULL, 3, 1, NULL, 0, '2026-11-19 13:43:58', '2026-11-19 13:43:58');
INSERT INTO `menu` VALUES (5, 4, '角色管理', '/home/system/role', NULL, 1, 1, 12, 0, '2026-11-19 13:43:58', '2026-11-19 13:43:58');
INSERT INTO `menu` VALUES (6, 4, '权限管理', '/home/system/permission', NULL, 2, 1, 12, 0, '2026-11-19 13:43:58', '2026-11-19 13:43:58');
INSERT INTO `menu` VALUES (7, 4, '菜单管理', '/home/system/menu', NULL, 3, 1, 16, 0, '2026-11-19 13:43:58', '2026-11-19 13:43:58');
INSERT INTO `menu` VALUES (8, NULL, '游戏分类', '/home/game', NULL, 10, 1, NULL, 0, '2026-11-19 14:56:29', '2026-11-19 14:57:03');
INSERT INTO `menu` VALUES (9, 8, '游戏分类列表', '/home/system/gameCategory/list', NULL, 1, 1, NULL, 0, '2026-11-19 14:56:55', '2026-11-19 14:56:55');
INSERT INTO `menu` VALUES (10, 8, '服务分类', '/home/system/serviceItem/list', NULL, 2, 1, NULL, 0, '2026-11-21 07:31:04', '2026-11-21 07:31:04');
INSERT INTO `menu` VALUES (11, 8, '陪玩师列表', '/home/companion/list', NULL, 3, 1, NULL, 0, '2026-11-21 21:11:31', '2026-11-21 21:11:31');
INSERT INTO `menu` VALUES (12, 8, '轮播图列表', '/home/banner/list', NULL, 4, 1, NULL, 0, '2026-11-22 05:38:57', '2026-11-22 05:38:57');
INSERT INTO `menu` VALUES (13, 8, '预约管理', '/home/booking/list', NULL, 5, 1, NULL, 0, '2026-11-24 06:10:25', '2026-11-24 06:29:57');
INSERT INTO `menu` VALUES (14, 8, '订单管理', '/home/order/list', NULL, 0, 1, NULL, 0, '2026-11-26 03:03:55', '2026-11-26 03:03:55');
INSERT INTO `menu` VALUES (15, 8, '资料库', '/home/knowledge-base', NULL, 0, 1, NULL, 0, '2026-12-10 22:52:58', '2026-12-10 22:52:58');

-- ----------------------------
-- Table structure for pay_order
-- ----------------------------
DROP TABLE IF EXISTS `pay_order`;
CREATE TABLE `pay_order`  (
  `order_id` int(11) NOT NULL AUTO_INCREMENT COMMENT '订单ID',
  `order_no` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL COMMENT '订单号(OP+时间戳+随机)',
  `booking_id` int(11) NOT NULL COMMENT '关联预约ID(booking表)',
  `user_id` int(11) NOT NULL COMMENT '下单用户ID(user表)',
  `amount` int(11) NOT NULL COMMENT '应付金额(元), 下单时从booking.total_amount快照',
  `status` int(11) NOT NULL COMMENT '状态(0待支付 1已支付 2已关闭 3已退款)',
  `pay_time` datetime NULL DEFAULT NULL COMMENT '支付完成时间',
  `close_reason` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '关闭原因',
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`order_id`) USING BTREE,
  UNIQUE INDEX `order_no`(`order_no`) USING BTREE,
  INDEX `ix_pay_order_booking_id`(`booking_id`) USING BTREE,
  INDEX `ix_pay_order_user_id`(`user_id`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 12 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of pay_order
-- ----------------------------
INSERT INTO `pay_order` VALUES (1, 'OP202611260255137667667233481318', 16, 8, 32, 2, '2026-11-26 02:55:17', '预约取消联动关闭: 自测取消', '2026-11-26 02:55:13', '2026-11-26 02:57:46');
INSERT INTO `pay_order` VALUES (2, 'OP202611260349436891624281150625', 18, 8, 32, 3, '2026-11-26 03:49:44', '预约取消联动: 前台退款联动测试', '2026-11-26 03:49:44', '2026-11-26 03:49:44');
INSERT INTO `pay_order` VALUES (3, 'OP202611260643576375630648544963', 19, 2, 45, 1, '2026-11-26 06:44:07', NULL, '2026-11-26 06:43:58', '2026-11-26 06:44:07');
INSERT INTO `pay_order` VALUES (4, 'OP202611260649509359161821365574', 20, 2, 50, 2, NULL, '1', '2026-11-26 06:49:50', '2026-11-26 15:11:15');
INSERT INTO `pay_order` VALUES (5, 'OP202611260649505744352608340394', 20, 2, 50, 2, NULL, '重复订单清理(并发竞态遗留)', '2026-11-26 06:49:50', '2026-11-26 06:56:13');
INSERT INTO `pay_order` VALUES (6, 'OP202611260655262993167967762105', 21, 8, 28, 2, NULL, '预约取消联动: -', '2026-11-26 06:55:27', '2026-11-26 20:54:16');
INSERT INTO `pay_order` VALUES (7, 'OP202611260707399442573626704136', 22, 8, 32, 2, NULL, '关闭订单释放时段测试', '2026-11-26 15:07:40', '2026-11-26 15:14:59');
INSERT INTO `pay_order` VALUES (8, 'OP202611260711548573801579149654', 23, 2, 50, 2, NULL, '1', '2026-11-26 15:11:55', '2026-11-26 15:12:12');
INSERT INTO `pay_order` VALUES (9, 'OP202611260715565791352831350860', 24, 2, 50, 2, NULL, '1', '2026-11-26 15:15:57', '2026-11-26 15:16:11');
INSERT INTO `pay_order` VALUES (10, 'OP202611260733031014214418283666', 25, 2, 50, 3, '2026-11-26 15:33:06', '预约取消联动: 1', '2026-11-26 15:33:03', '2026-11-26 15:34:18');
INSERT INTO `pay_order` VALUES (11, 'OP202611260745037940405070183326', 26, 2, 32, 2, NULL, '本人取消支付测试', '2026-11-26 15:45:04', '2026-11-26 15:45:04');

-- ----------------------------
-- Table structure for payment
-- ----------------------------
DROP TABLE IF EXISTS `payment`;
CREATE TABLE `payment`  (
  `payment_id` int(11) NOT NULL AUTO_INCREMENT COMMENT '支付流水ID',
  `payment_no` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL COMMENT '支付流水号(PM+时间戳+随机)',
  `order_id` int(11) NOT NULL COMMENT '订单ID(pay_order表)',
  `pay_channel` int(11) NOT NULL COMMENT '支付渠道(0模拟支付 预留1支付宝 2微信)',
  `amount` int(11) NOT NULL COMMENT '支付金额(元), 与订单金额一致性校验用',
  `status` int(11) NOT NULL COMMENT '状态(0支付中 1成功 2失败)',
  `callback_data` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT '回调/模拟回调附加数据',
  `paid_at` datetime NULL DEFAULT NULL COMMENT '成功时间',
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`payment_id`) USING BTREE,
  UNIQUE INDEX `payment_no`(`payment_no`) USING BTREE,
  INDEX `ix_payment_order_id`(`order_id`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 5 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of payment
-- ----------------------------
INSERT INTO `payment` VALUES (1, 'PM20261126025516127777705092240442712778535802972656959193210895', 1, 0, 32, 1, NULL, '2026-11-26 02:55:17', '2026-11-26 02:55:17', '2026-11-26 02:55:17');
INSERT INTO `payment` VALUES (2, 'PM20261126034944525519671705372721920277939894926418136668176157', 2, 0, 32, 1, NULL, '2026-11-26 03:49:44', '2026-11-26 03:49:44', '2026-11-26 03:49:44');
INSERT INTO `payment` VALUES (3, 'PM20261126064407927113029337269382153057643433399235306989687233', 3, 0, 45, 1, NULL, '2026-11-26 06:44:07', '2026-11-26 06:44:07', '2026-11-26 06:44:07');
INSERT INTO `payment` VALUES (4, 'PM20261126073305433567475824217200329592586789516263011591598116', 10, 0, 50, 1, NULL, '2026-11-26 15:33:06', '2026-11-26 15:33:06', '2026-11-26 15:33:06');

-- ----------------------------
-- Table structure for permission
-- ----------------------------
DROP TABLE IF EXISTS `permission`;
CREATE TABLE `permission`  (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `code` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `name` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `description` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `is_deleted` tinyint(1) NOT NULL DEFAULT 0,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `code`(`code`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 26 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of permission
-- ----------------------------
INSERT INTO `permission` VALUES (1, 'article:read', '查看文章', '查看文章列表和详情', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (2, 'article:create', '创建文章', '创建新文章', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (3, 'article:update', '更新文章', '修改文章内容', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (4, 'article:update:own', '更新自己的文章', '仅修改自己创建的文章', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (5, 'article:delete', '删除文章', '删除任意文章', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (6, 'article:delete:own', '删除自己的文章', '仅删除自己创建的文章', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (7, 'user:read', '查看用户', '查看用户列表', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (8, 'user:create', '创建用户', '注册新用户', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (9, 'user:update', '修改用户', '修改用户信息', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (10, 'user:delete', '删除用户', '删除用户', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (11, 'user:assign_role', '分配角色', '给用户分配角色', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (12, 'role:read', '查看角色', '查看角色列表', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (13, 'role:create', '创建角色', '创建新角色', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (14, 'role:update', '修改角色', '修改角色信息和权限', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (15, 'role:delete', '删除角色', '删除角色', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `permission` VALUES (16, 'menu:read', '查看菜单', '查看菜单树和菜单详情', 0, '2026-11-19 13:31:11', '2026-11-19 13:31:11');
INSERT INTO `permission` VALUES (17, 'menu:create', '创建菜单', '创建导航菜单', 0, '2026-11-19 13:31:11', '2026-11-19 13:31:11');
INSERT INTO `permission` VALUES (18, 'menu:update', '修改菜单', '修改菜单信息及其层级', 0, '2026-11-19 13:31:11', '2026-11-19 13:31:11');
INSERT INTO `permission` VALUES (19, 'menu:delete', '删除菜单', '删除菜单', 0, '2026-11-19 13:31:11', '2026-11-19 13:31:11');
INSERT INTO `permission` VALUES (20, 'booking:create', '创建预约', '下单预约陪玩服务', 0, '2026-11-24 04:18:08', '2026-11-24 04:18:08');
INSERT INTO `permission` VALUES (21, 'booking:read', '查看任意预约', '跨属主查看预约详情/列表', 0, '2026-11-24 04:18:08', '2026-11-24 04:18:08');
INSERT INTO `permission` VALUES (22, 'booking:manage', '管理预约', '代替陪玩师/用户操作预约状态', 0, '2026-11-24 04:18:08', '2026-11-24 04:18:08');
INSERT INTO `permission` VALUES (23, 'order:create', '创建订单', '从预约创建支付订单并支付', 0, '2026-11-26 02:41:46', '2026-11-26 02:41:46');
INSERT INTO `permission` VALUES (24, 'order:read', '查看任意订单', '跨属主查看订单详情/列表', 0, '2026-11-26 02:41:46', '2026-11-26 02:41:46');
INSERT INTO `permission` VALUES (25, 'order:manage', '管理订单', '管理端订单列表/统计/关闭', 0, '2026-11-26 02:41:46', '2026-11-26 02:41:46');

-- ----------------------------
-- Table structure for role
-- ----------------------------
DROP TABLE IF EXISTS `role`;
CREATE TABLE `role`  (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `name` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `description` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `is_deleted` tinyint(1) NOT NULL DEFAULT 0,
  `created_at` datetime NOT NULL,
  `updated_at` datetime NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `name`(`name`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 5 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of role
-- ----------------------------
INSERT INTO `role` VALUES (1, 'admin', '管理员，拥有所有权限', 0, '2026-09-08 01:57:26', '2026-09-08 01:57:26');
INSERT INTO `role` VALUES (2, 'author', '作者，可以创建和管理自己的文章', 0, '2026-09-08 01:57:56', '2026-09-08 01:57:56');
INSERT INTO `role` VALUES (3, 'user', '普通用户，仅能查看文章', 0, '2026-09-08 01:57:56', '2026-09-08 01:57:56');
INSERT INTO `role` VALUES (4, 'companion', '陪玩师，游戏陪玩服务提供者（权限待定）', 0, '2026-11-21 13:30:45', '2026-11-21 13:30:45');

-- ----------------------------
-- Table structure for role_permission
-- ----------------------------
DROP TABLE IF EXISTS `role_permission`;
CREATE TABLE `role_permission`  (
  `role_id` int(11) NOT NULL,
  `permission_id` int(11) NOT NULL,
  PRIMARY KEY (`role_id`, `permission_id`) USING BTREE,
  INDEX `permission_id`(`permission_id`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = FIXED;

-- ----------------------------
-- Records of role_permission
-- ----------------------------
INSERT INTO `role_permission` VALUES (1, 1);
INSERT INTO `role_permission` VALUES (1, 2);
INSERT INTO `role_permission` VALUES (1, 3);
INSERT INTO `role_permission` VALUES (1, 4);
INSERT INTO `role_permission` VALUES (1, 5);
INSERT INTO `role_permission` VALUES (1, 6);
INSERT INTO `role_permission` VALUES (1, 7);
INSERT INTO `role_permission` VALUES (1, 8);
INSERT INTO `role_permission` VALUES (1, 9);
INSERT INTO `role_permission` VALUES (1, 10);
INSERT INTO `role_permission` VALUES (1, 11);
INSERT INTO `role_permission` VALUES (1, 12);
INSERT INTO `role_permission` VALUES (1, 13);
INSERT INTO `role_permission` VALUES (1, 14);
INSERT INTO `role_permission` VALUES (1, 15);
INSERT INTO `role_permission` VALUES (1, 16);
INSERT INTO `role_permission` VALUES (1, 17);
INSERT INTO `role_permission` VALUES (1, 18);
INSERT INTO `role_permission` VALUES (1, 19);
INSERT INTO `role_permission` VALUES (1, 20);
INSERT INTO `role_permission` VALUES (1, 21);
INSERT INTO `role_permission` VALUES (1, 22);
INSERT INTO `role_permission` VALUES (1, 23);
INSERT INTO `role_permission` VALUES (1, 24);
INSERT INTO `role_permission` VALUES (1, 25);
INSERT INTO `role_permission` VALUES (2, 1);
INSERT INTO `role_permission` VALUES (2, 2);
INSERT INTO `role_permission` VALUES (2, 4);
INSERT INTO `role_permission` VALUES (2, 6);
INSERT INTO `role_permission` VALUES (3, 1);
INSERT INTO `role_permission` VALUES (3, 20);
INSERT INTO `role_permission` VALUES (3, 23);
INSERT INTO `role_permission` VALUES (4, 20);
INSERT INTO `role_permission` VALUES (4, 23);

-- ----------------------------
-- Table structure for service_item
-- ----------------------------
DROP TABLE IF EXISTS `service_item`;
CREATE TABLE `service_item`  (
  `service_id` int(11) NOT NULL AUTO_INCREMENT COMMENT '服务项目id',
  `service_name` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL COMMENT '服务名称',
  `image` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '服务图片URL',
  `description` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL DEFAULT NULL COMMENT '描述',
  `status` int(11) NOT NULL DEFAULT 0 COMMENT '状态(0启用 1停用)',
  `service_sort` int(11) NOT NULL DEFAULT 0 COMMENT '排序',
  `created_at` datetime NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` datetime NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`service_id`) USING BTREE,
  UNIQUE INDEX `uk_service_name`(`service_name` ASC) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 41 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_bin COMMENT = '服务项目' ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of service_item
-- ----------------------------
INSERT INTO `service_item` VALUES (20, '英雄联盟-钻石排位陪练3', '/img/lol_diamond.jpg', '峡谷之巅大师段位，包C不混，声音好听会聊天', 0, 1, '2026-11-21 15:14:03', '2026-11-21 07:35:02');
INSERT INTO `service_item` VALUES (21, '英雄联盟-大乱斗娱乐', '/img/lol_aram.jpg', '快乐大乱斗，英雄海，可前排抗伤可后排输出', 0, 2, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (22, '王者荣耀-星耀包C上分', '/img/hok_rank.jpg', '国服打野带飞，胜率保障，轻松上王者', 0, 3, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (23, '王者荣耀-全英雄教学', '/img/hok_teach.jpg', '一对一复盘指导，意识与操作全面提升', 0, 4, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (24, '和平精英-钢枪带飞', '/img/pubgm_gun.jpg', '王牌KD8+，刚枪猛男，带你把把吃鸡', 0, 5, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (25, '和平精英-苟分上战神', '/img/pubgm_survive.jpg', '苟分专家，战术运营，轻松苟进决赛圈', 0, 6, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (26, 'CSGO-完美平台冲分', '/img/csgo_rank.jpg', '完美S段位，突破手/狙击手，战术指挥清晰', 0, 7, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (27, 'CSGO-休闲娱乐教学', '/img/csgo_teach.jpg', '急停、压枪、身法教学，萌新快速进阶', 0, 8, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (28, '原神-深渊满星代打', '/img/genshin_abyss.jpg', '全角色图鉴，手法精湛，保证深渊12层满星', 0, 9, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (29, '原神-探索度代肝', '/img/genshin_map.jpg', '须弥/枫丹满探索度，神瞳全收集，纯手工无封号风险', 0, 10, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (30, '永劫无间-单排修罗陪', '/img/naraka_solo.jpg', '单排修罗，身法秀得飞起，振刀准，可1v3', 0, 11, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (31, '永劫无间-三排带妹', '/img/naraka_team.jpg', '三排指挥位，保你安全，情绪价值拉满', 0, 12, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (32, '云顶之弈-阵容教学', '/img/tft_teach.jpg', '大师段位，精通版本强势阵容，连麦耐心教运营', 0, 13, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (33, '无畏契约-战术指导', '/img/valorant_teach.jpg', '超凡段位，烟位/信息位，擅长残局处理与战术规划', 0, 14, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (34, '蛋仔派对-娱乐闯关', '/img/egg_party.jpg', '巅峰凤凰蛋，带过图，幽默风趣搞笑女/男', 0, 15, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (35, '第五人格-殿堂级陪玩', '/img/idv_rank.jpg', '屠夫/人类双殿堂，意识流，带你躺赢', 0, 16, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (36, '金铲铲之战-双排上分', '/img/tft_mobile.jpg', '双排稳定上分，可以帮你卡牌卡装备', 0, 17, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (37, '穿越火线-爆破模式', '/img/cf_bomb.jpg', '枪王段位，AK/M4精准爆头，带你体验穿点乐趣', 0, 18, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (38, '绝地求生-PUBG连麦聊天', '/img/pubg_chat.jpg', '不玩游戏纯聊天，治愈系声音，树洞倾听', 0, 19, '2026-11-21 15:14:03', '2026-11-21 15:14:03');
INSERT INTO `service_item` VALUES (39, '综合-游戏语音哄睡', '/img/sleep_talk.jpg', '深夜电台，温柔哄睡，讲故事/读文（暂不接单）', 1, 20, '2026-11-21 15:14:03', '2026-11-21 15:14:03');

-- ----------------------------
-- Table structure for user
-- ----------------------------
DROP TABLE IF EXISTS `user`;
CREATE TABLE `user`  (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `username` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `password` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `nickname` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NULL DEFAULT NULL,
  `avatar` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NULL DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `is_deleted` tinyint(1) NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `username_UNIQUE`(`username` ASC) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 28 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_unicode_ci ROW_FORMAT = DYNAMIC;

-- ----------------------------
-- Records of user
-- ----------------------------
INSERT INTO `user` VALUES (1, 'xiaoming', '$2b$12$DnZ2ciQ5rJa4SuX6iNYopukir1mSS8s/7aVN0S0thzGQim2LlWvSm', NULL, NULL, '2026-05-04 11:56:14', '2026-05-04 16:59:43', 0);
INSERT INTO `user` VALUES (2, 'xiaoming2', '$2b$12$knGhyOYS5W6c34Y70El7IurvKQIkH03SuKA0vvgBNeimdlmprQUC6', NULL, NULL, '2026-05-04 14:45:57', '2026-05-04 17:42:50', 0);
INSERT INTO `user` VALUES (3, 'test', '$2b$12$Qfx5pKrGaoSxhpXON1639OTU1ZepSQMfYiqHcHgeaUks.8wKfYk1G', NULL, NULL, '2026-09-10 02:01:17', '2026-09-10 02:01:17', 0);
INSERT INTO `user` VALUES (4, 'xiaoming8', '$2b$12$LuSWsakjUWsoeP.zaQmlvuH7t6tYBJwBR3dHc7VnRy6mAoZvqJ1kG', NULL, NULL, '2026-09-11 01:42:12', '2026-09-11 01:42:12', 0);
INSERT INTO `user` VALUES (5, 'smoke_c6313996', '$2b$12$lnUYzIuIdyZCM92A8JOKDuTduBB3UkhVPsSNny8/1a1b9ShEoqaMK', NULL, NULL, '2026-10-04 07:03:44', '2026-10-04 07:03:44', 0);
INSERT INTO `user` VALUES (6, 'smoke_d8b0d78c', '$2b$12$IOfKrg0BzZbESi1uyPL6se/Ly1hn5hge4KbYYwC3C3kTSrTZlX6oO', NULL, NULL, '2026-10-04 07:07:46', '2026-10-04 07:07:47', 1);
INSERT INTO `user` VALUES (7, 'smoke_o_d8b0d78c', '$2b$12$C/mdbRPijTFstXoNu/esfeTF.knkQx0lOwps26i.qca0bTTwh09sq', NULL, NULL, '2026-10-04 07:07:47', '2026-10-04 07:07:47', 0);
INSERT INTO `user` VALUES (8, 'admin', '$2b$12$3nvx9fpG3vSw.xzU1OZnQ.7UkkY0Tzh.UMJG5bn4SLaeyA1YVALjO', NULL, NULL, '2026-11-19 13:32:02', '2026-11-19 13:32:02', 0);
INSERT INTO `user` VALUES (9, 'smoke_del_gc', '$2b$12$yyJssaTnhNAQdQ8p0R3PnuS4MXaTG9xh0Wv.FCWuLXEghfRhfAPti', NULL, NULL, '2026-11-21 04:18:12', '2026-11-21 04:18:12', 0);
INSERT INTO `user` VALUES (10, 'companion_test', '$2b$12$QF7csZ7uZMC5vNQtqLOye.pt3D4epYIqmcOLtkhCjBc3fUQfjSnoC', NULL, NULL, '2026-11-21 13:00:12', '2026-11-21 13:05:00', 0);

-- ----------------------------
-- Table structure for user_role
-- ----------------------------
DROP TABLE IF EXISTS `user_role`;
CREATE TABLE `user_role`  (
  `user_id` int(11) NOT NULL,
  `role_id` int(11) NOT NULL,
  PRIMARY KEY (`user_id`, `role_id`) USING BTREE,
  INDEX `role_id`(`role_id`) USING BTREE
) ENGINE = MyISAM AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = FIXED;

-- ----------------------------
-- Records of user_role
-- ----------------------------
INSERT INTO `user_role` VALUES (1, 1);
INSERT INTO `user_role` VALUES (1, 4);
INSERT INTO `user_role` VALUES (2, 3);
INSERT INTO `user_role` VALUES (2, 4);
INSERT INTO `user_role` VALUES (3, 4);
INSERT INTO `user_role` VALUES (4, 2);
INSERT INTO `user_role` VALUES (4, 4);
INSERT INTO `user_role` VALUES (5, 4);
INSERT INTO `user_role` VALUES (6, 2);
INSERT INTO `user_role` VALUES (7, 1);
INSERT INTO `user_role` VALUES (8, 1);
INSERT INTO `user_role` VALUES (9, 4);
INSERT INTO `user_role` VALUES (10, 1);

SET FOREIGN_KEY_CHECKS = 1;
