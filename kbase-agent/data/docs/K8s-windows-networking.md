# Kubernetes · Windows 网络

Kubernetes 支持运行 Linux 或 Windows 节点。你可以在统一集群内混布这两种节点。本页提供了特定于 Windows 操作系统的网络概述。

## Windows 容器网络

Windows HNS 和 vSwitch 实现命名空间划分，且可以按需为 Pod 或容器创建虚拟 NIC。然而，诸如 DNS、路由和指标等许多配置将存放在 Windows 注册表数据库中，而不是像 Linux 将这些配置作为文件存放在 /etc 内。针对容器的 Windows 注册表与主机的注册表是分开的，因此将 /etc/resolv.conf 从主机映射到一个容器的类似概念与 Linux 上的效果不同。这些必须使用容器环境中运行的 Windows API 进行配置。因此，实现 CNI 时需要调用 HNS，而不是依赖文件映射将网络详情传递到 Pod 或容器中。

## 网络模式

如上所述，Windows 通过 VXLAN 网络后端（Beta 支持；委派给 win-overlay）和 host-gateway 网络后端（稳定支持；委派给 win-bridge）也支持 Flannel 的 CNI 插件。

此插件支持委派给参考 CNI 插件（win-overlay、win-bridge）之一，配合使用 Windows 上的 Flannel 守护程序（Flanneld），以便自动分配节点子网租赁并创建 HNS 网络。该插件读取自己的配置文件（cni.conf），并聚合 FlannelD 生成的 subnet.env 文件中的环境变量。然后，委派给网络管道的参考 CNI 插件之一，并将包含节点分配子网的正确配置发送给 IPAM 插件（例如：host-local）。

## 负载均衡和 Service

Windows 容器网络与 Linux 网络有着很重要的差异。更多细节和背景信息，参考 Microsoft Windows 容器网络文档。
