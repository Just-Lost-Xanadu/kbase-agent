# Kubernetes · Downward API

对于容器来说，在不与 Kubernetes 过度耦合的情况下，拥有关于自身的信息有时是很有用的。Downward API 允许容器在不使用 Kubernetes 客户端或 API 服务器的情况下获得自己或集群的信息。

例如，现有应用程序假设某特定的周知的环境变量是存在的，其中包含唯一标识符。一种方法是对应用程序进行封装，但这很繁琐且容易出错，并且违背了低耦合的目标。更好的选择是使用 Pod 名称作为标识符，并将 Pod 名称注入到周知的环境变量中。

## 可用字段

只有部分 Kubernetes API 字段可以通过 Downward API 使用。本节列出了你可以使用的字段。

你可以使用 fieldRef 传递来自可用的 Pod 级字段的信息。在 API 层面，一个 Pod 的 spec 总是定义了至少一个 Container。你可以使用 resourceFieldRef 传递来自可用的 Container 级字段的信息。

## 可通过 fieldRef 获得的信息

metadata.annotations['']: Pod 的注解 的值（例如：metadata.annotations['myannotation']）

metadata.labels['']: Pod 的标签 的值（例如：metadata.labels['mylabel']）

status.hostIPs: 这组 IP 地址是 status.hostIP 的双协议栈版本，第一个 IP 始终与 status.hostIP 相同。

status.podIP: Pod 的主 IP 地址（通常是其 IPv4 地址）

status.podIPs: 这组 IP 地址是 status.podIP 的双协议栈版本, 第一个 IP 始终与 status.podIP 相同。

## 可通过 resourceFieldRef 获得的信息

容器的 CPU 和内存资源可以在容器运行时调整大小。如果发生这种情况，Downward API 卷将会被更新，但是环境变量不会被更新，除非容器重启。更多详情请参见调整分配给容器的 CPU 和内存资源。

## 资源限制的后备信息

如果没有为容器指定 CPU 和内存限制时尝试使用 Downward API 暴露该信息，那么 kubelet 默认会根据节点可分配资源计算并暴露 CPU 和内存的最大可分配值。
