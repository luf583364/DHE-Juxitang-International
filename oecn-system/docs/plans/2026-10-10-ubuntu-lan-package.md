# Ubuntu 内网安装包

用户要求：在 luf@luf-acloud 的 ~/apps 解压安装，通过 http://172.18.0.195:3030 访问。

1. 复用现有单机 Docker、Waitress、SQLite、私有数据目录和备份工具；新增明确的 RFC1918 IPv4 HTTP 源配置，保留默认域名 HTTPS 行为。
2. 安装包内使用指定 IP/3030 的 Caddy 和生产样例，代码解压为 ~/apps/oecn-system，持久数据仍位于 /srv/oecn。
3. 验证 HTTP 登录/CSRF/Cookie、拒绝公网 HTTP 和坏配置、原 HTTPS 配置及备份；制作不含真实数据和凭据的 tar.gz、校验文件和安装教程。

不修改已发布的 v1.0.0 标签，不操作用户服务器；本包需要服务器联网构建镜像。
