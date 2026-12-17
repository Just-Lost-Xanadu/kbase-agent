# Kubernetes · 关于 CGroup v2

kubelet 和底层容器运行时都需要对接 CGroup 来强制执行为 Pod 和容器管理资源，这包括为容器化工作负载配置 CPU/内存请求和限制。

Linux 中有两个 CGroup 版本：CGroup v1 和 CGroup v2。CGroup v2 是新一代的 cgroup API。

## 什么是 CGroup v2？

CGroup v2 是 Linux cgroup API 的下一个版本。CGroup v2 提供了一个具有增强资源管理能力的统一控制系统。

一些 Kubernetes 特性专门使用 CGroup v2 来增强资源管理和隔离。例如，MemoryQoS 特性改进了内存 QoS 并依赖于 CGroup v2 原语。

## 使用 CGroup v2

使用 CGroup v2 的推荐方法是使用一个默认启用 CGroup v2 的 Linux 发行版。

## Linux 发行版 CGroup v2 支持

你还可以通过修改内核 cmdline 引导参数在你的 Linux 发行版上手动启用 CGroup v2。如果你的发行版使用 GRUB，则应在 /etc/default/grub 下的 GRUB_CMDLINE_LINUX 中添加 systemd.unified_cgroup_hierarchy=1，然后执行 sudo update-grub。不过，推荐的方法仍是使用一个默认已启用 CGroup v2 的发行版。

## 迁移到 CGroup v2

要迁移到 CGroup v2，需确保满足要求，然后升级到一个默认启用 CGroup v2 的内核版本。

kubelet 能够自动检测操作系统是否运行在 CGroup v2 上并相应调整其操作，无需额外配置。

切换到 CGroup v2 时，用户体验应没有任何明显差异，除非用户直接在节点上或从容器内访问 CGroup 文件系统。

## 弃用 CGroup v1

Kubernetes 已弃用 CGroup v1。移除将遵循 Kubernetes 弃用策略。

默认情况下，kubelet 将不再在 CGroup v1 节点上启动。要禁用此设置，集群管理员应在 kubelet 配置文件中将 failCgroupV1 设置为 false。
