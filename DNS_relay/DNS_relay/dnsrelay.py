import socket

# 配置参数，和课件示例保持一致
LISTEN_ADDR = ("0.0.0.0", 53)

UPSTREAM_DNS = ("8.8.8.8", 53)
DB_FILE = "dnsrelay.txt"

# 加载本地域名映射表 dnsrelay.txt
def load_local_db():
    domain_ip_map = {}
    try:
        f = open(DB_FILE, "r", encoding="utf-8")
        for line in f.readlines():
            line = line.strip()
            if not line:
                continue
            domain, ip = line.split()
            domain_ip_map[domain] = ip
        f.close()
    except:
        print("未找到本地数据库文件，所有域名将转发上游DNS")
    return domain_ip_map

# 从DNS报文中提取查询域名
def get_query_domain(packet):
    ptr = 12
    domain_parts = []
    while True:
        length = packet[ptr]
        ptr += 1
        if length == 0:
            break
        part = packet[ptr:ptr+length].decode("utf-8")
        domain_parts.append(part)
        ptr += length
    domain = ".".join(domain_parts)
    # 取出问题段整体数据
    question_data = packet[12:ptr+4]
    header_data = packet[:12]
    return domain, header_data, question_data

# 构造本地DNS响应报文（修复to_bytes语法错误）
def build_response(header, question, ip, is_nxdomain):
    resp_header = bytearray(header)
    # 设置QR=1，标识为响应包
    flag = int.from_bytes(resp_header[2:4], byteorder="big")
    flag |= 0x8000
    if is_nxdomain:
        # RCODE=3 不存在域名（课件case1）
        flag |= 0x0003
    else:
        flag = flag & 0xFFF0
    # 修复：只传长度+byteorder，删除多余数字2
    resp_header[2:4] = flag.to_bytes(2, byteorder="big")
    # 应答记录数量设为1
    resp_header[6:8] = (1).to_bytes(2, byteorder="big")
    response = resp_header + question

    if not is_nxdomain:
        # 组装A记录资源记录
        rr_name = b"\xc0\x0c"
        rr_type = (1).to_bytes(2, byteorder="big")
        rr_class = (1).to_bytes(2, byteorder="big")
        ttl = (300).to_bytes(4, byteorder="big")
        ip_bytes = socket.inet_aton(ip)
        data_len = (4).to_bytes(2, byteorder="big")
        response += rr_name + rr_type + rr_class + ttl + data_len + ip_bytes
    return bytes(response)

def main():
    # 加载本地域名库
    domain_map = load_local_db()
    # 创建UDP套接字，监听53端口
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server_sock.bind(LISTEN_ADDR)
    print(f"DNS Relay 启动，监听 {LISTEN_ADDR[0]}:{LISTEN_ADDR[1]}，上游DNS：{UPSTREAM_DNS[0]}")

    while True:
        # 接收客户端DNS查询
        data, client = server_sock.recvfrom(512)
        print(f"收到来自 {client} 的DNS请求")
        domain, header, question = get_query_domain(data)
        print(f"查询域名：{domain}")

        if domain in domain_map:
            target_ip = domain_map[domain]
            if target_ip == "0.0.0.0":
                # Case1：返回no such name，RCODE=3
                reply = build_response(header, question, "", is_nxdomain=True)
            else:
                # Case2：本地存在域名，直接返回对应IP
                reply = build_response(header, question, target_ip, is_nxdomain=False)
            server_sock.sendto(reply, client)
            print(f"已向 {client} 发送应答\n")
        else:
            # Case3：本地无记录，转发给上游DNS
            forward_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            forward_sock.sendto(data, UPSTREAM_DNS)
            upstream_reply, _ = forward_sock.recvfrom(512)
            server_sock.sendto(upstream_reply, client)
            forward_sock.close()
            print(f"已转发上游并回复 {client}\n")

if __name__ == "__main__":
    main()