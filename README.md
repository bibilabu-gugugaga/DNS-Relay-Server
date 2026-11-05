# DNS Relay (基于 UDP Socket 的域名解析中继器)

本项目为**通信与网络课程设计**作品，基于 Python 语言与原生 UDP Socket 编程实现。DNS Relay 充当 DNS 客户端与上级 DNS 服务器之间的中继介质，能够接收客户端的 DNS 查询请求，根据本地域名数据库（`dnsrelay.txt`）决定是直接返回 A 记录解析、屏蔽域名（返回 NXDOMAIN），还是转发给上级 DNS 服务器。

---

## 🚀 核心功能特性

系统完整支持 DNS 解析的三个核心场景（Case 1 ~ Case 3）：

1. **Case 1：域名屏蔽 (Domain Blocking)**
   * **触发条件**：本地数据库中存在该域名，且绑定的 IP 为 `0.0.0.0`。
   * **处理逻辑**：不向外部转发，直接构造返回 `RCODE=3` (`NXDOMAIN` / `No such name`) 响应报文，阻止对该域名的访问。
2. **Case 2：本地解析 (Local Resolution)**
   * **触发条件**：本地数据库中存在该域名，且对应正常的 IPv4 地址。
   * **处理逻辑**：直接构造带 A 记录的 DNS 响应报文并返回客户端。
3. **Case 3：转发解析 (Upstream Forwarding)**
   * **触发条件**：本地数据库中不存在该域名（未命中）。
   * **处理逻辑**：将原始 DNS 请求报文通过 UDP 转发至指定的上级 DNS 服务器（如 `8.8.8.8` 或 `223.5.5.5`），获取上游响应后再原样返回给客户端。

---

## 🛠️ 系统架构与设计

### 1. 系统结构图
```text
  DNS Client / Resolver
           |
           | DNS Query (UDP)
           v
+-----------------------------------+
|             DNS Relay             |
|  1. 监听 UDP 53 端口               |
|  2. 解析 DNS Header & Question     |
|  3. 匹配本地域名映射表              |
|  4. 本地应答或转发上游             |
+-----------------------------------+
           |
           | 未命中时转发 Query (UDP)
           v
   Upstream DNS Server
     (e.g., 8.8.8.8:53)
