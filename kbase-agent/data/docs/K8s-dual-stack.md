# Kubernetes · IPv4/IPv6 双协议栈

IPv4/IPv6 双协议栈网络能够将 IPv4 和 IPv6 地址分配给 Pod 和 Service。

从 1.21 版本开始，Kubernetes 集群默认启用 IPv4/IPv6 双协议栈网络，以支持同时分配 IPv4 和 IPv6 地址。

## 配置 IPv4/IPv6 双协议栈

IPv4 CIDR 的一个例子：10.244.0.0/16（尽管你会提供你自己的地址范围）。

IPv6 CIDR 的一个例子：fdXY:IJKL:MNOP:15::/64（这里演示的是格式而非有效地址 - 请看 RFC 4193）。

## Service

Service 的地址族默认为第一个服务集群 IP 范围的地址族（通过 kube-apiserver 的--service-cluster-ip-range 参数配置）。

如果你想要定义哪个 IP 族用于单栈或定义双栈 IP 族的顺序，可以通过设置 Service 上的可选字段 .spec.ipFamilies 来选择地址族。

.spec.ipFamilies 字段修改是有条件的：你可以添加或删除第二个 IP 地址族，但你不能更改现有 Service 的主要 IP 地址族。

## 现有 Service 的双栈默认值

下面示例演示了在 Service 已经存在的集群上新启用双栈时的默认行为。（将现有集群升级到 1.21 或者更高版本会启用双协议栈支持。）

## 无选择算符的无头服务

对于不带选择算符的无头服务，若没有显式设置 .spec.ipFamilyPolicy，则 .spec.ipFamilyPolicy 字段默认设置为 RequireDualStack。

## LoadBalancer 类型 Service

为了使用双栈的负载均衡器类型 Service，你的云驱动必须支持 IPv4 和 IPv6 的负载均衡器。

## 出站流量

如果你要启用出站流量，以便使用非公开路由 IPv6 地址的 Pod 到达集群外地址（例如公网），则需要通过透明代理或 IP 伪装等机制使 Pod 使用公共路由的 IPv6 地址。ip-masq-agent 项目支持在双栈集群上进行 IP 伪装。

## Windows 支持

Windows 上的 Kubernetes 不支持单栈“仅 IPv6” 网络。 然而，对于 Pod 和节点而言，仅支持单栈形式 Service 的双栈 IPv4/IPv6 网络是被支持的。

关于 Windows 的不同网络模式，你可以进一步阅读 Windows 上的网络。
