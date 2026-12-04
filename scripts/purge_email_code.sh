#!/bin/bash
# 每天清一次验证码表：超过 1 天的记录全部删掉（含 QQ、邮箱、IP）
mysql -uqiu_web -phjx200776 qiu_web -e "
DELETE FROM email_code WHERE created_at < NOW() - INTERVAL 1 DAY;
" 2>/dev/null
