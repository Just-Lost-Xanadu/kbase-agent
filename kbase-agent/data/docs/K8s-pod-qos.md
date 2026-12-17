# Kubernetes · Pod QoS 类

本页介绍 Kubernetes 中的 服务质量（Quality of Service，QoS） 类，阐述 Kubernetes 如何根据为 Pod 中的容器指定的资源约束为每个 Pod 设置 QoS 类。Kubernetes 依赖这种分类来决定当 Node 上没有足够可用资源时要驱逐哪些 Pod。

## QoS 类

Kubernetes 对你运行的 Pod 进行分类，并将每个 Pod 分配到特定的 QoS 类中。Kubernetes 使用这种分类来影响不同 Pod 被处理的方式。Kubernetes 基于 Pod 中容器的资源请求进行分类，同时确定这些请求如何与资源限制相关。这称为服务质量 (QoS) 类。Kubernetes 基于每个 Pod 中容器的资源请求和限制为 Pod 设置 QoS 类。Kubernetes 使用 QoS 类来决定从遇到节点压力的 Node 中驱逐哪些 Pod。可选的 QoS 类有 Guaranteed、Burstable 和 BestEffort。当一个 Node 耗尽资源时，Kubernetes 将首先驱逐在该 Node 上运行的 BestEffort Pod，然后是 Burstable Pod，最后是 Guaranteed Pod。当这种驱逐是由于资源压力时，只有超出资源请求的 Pod 才是被驱逐的候选对象。

## Guaranteed

Guaranteed Pod 具有最严格的资源限制，并且最不可能面临驱逐。在这些 Pod 超过其自身的限制或者没有可以从 Node 抢占的低优先级 Pod 之前，这些 Pod 保证不会被杀死。这些 Pod 不可以获得超出其指定 limit 的资源。这些 Pod 也可以使用 static CPU 管理策略来使用独占的 CPU。

## Burstable

Burstable Pod 有一些基于 request 的资源下限保证，但不需要特定的 limit。如果未指定 limit，则默认为其 limit 等于 Node 容量，这允许 Pod 在资源可用时灵活地增加其资源。在由于 Node 资源压力导致 Pod 被驱逐的情况下，只有在所有 BestEffort Pod 被驱逐后这些 Pod 才会被驱逐。因为 Burstable Pod 可以包括没有资源 limit 或资源 request 的容器，所以 Burstable Pod 可以尝试使用任意数量的节点资源。

## BestEffort

BestEffort QoS 类中的 Pod 可以使用未专门分配给其他 QoS 类中的 Pod 的节点资源。例如若你有一个节点有 16 核 CPU 可供 kubelet 使用，并且你将 4 核 CPU 分配给一个 Guaranteed Pod，那么 BestEffort QoS 类中的 Pod 可以尝试任意使用剩余的 12 核 CPU。

如果节点遇到资源压力，kubelet 将优先驱逐 BestEffort Pod。

## 判据

如果 Pod 不满足 Guaranteed 或 Burstable 的判据，则它的 QoS 类为 BestEffort。换言之，只有当 Pod 中的所有容器没有内存 limit 或内存 request，也没有 CPU limit 或 CPU request，且 Pod 本身 也没有设置任何 Pod 级别的内存或 CPU 的 limit 或 request 时，Pod 才是 BestEffort。Pod 中的容器可以请求（除 CPU 或内存之外的）其他资源并且仍然被归类为 BestEffort。

## 使用 cgroup v2 的内存 QoS

内存 QoS 使用 CGroup v2 的内存控制器来管理 Kubernetes 中的内存抑制和保护。它使用 Pod 的 QoS 类来决定应用哪些 CGroup 设置，但不会改变 Pod 的分类方式。

默认的 kubelet 配置未启用内存节流或内存保护。要启用任一行为，请分别配置 memoryThrottlingFactor 或 memoryReservationPolicy。

## 内存抑制

内存节流由 kubelet 配置字段 memoryThrottlingFactor 控制。其默认值为 nil，这意味着 kubelet 不会设置 memory.high。要启用内存节流，请将 memoryThrottlingFactor 设置为大于 0 且小于或等于 1 的值。

例如，将 memoryThrottlingFactor 设置为 0.9 时，一个 request 为 256 MiB、limit 为 1 GiB 的容器，其 memory.high 会被设置为约 947 MiB。如果一个 Burstable Pod 没有内存限制，kubelet 会使用节点可分配内存来代替该限制。

对于 BestEffort 级别的 Pod（没有内存 request 或 limit），kubelet 会以零作为 request、以节点可分配内存代替 limit 来计算 memory.high。Guaranteed 级别的 Pod 不会被设置 memory.high，因为其 request 等于 limit。

## 配置内存预留

你可以独立配置任一字段。省略 memoryThrottlingFactor 可使 kubelet 不设置 memory.high，或设置 memoryReservationPolicy: None 以禁用内存保护。

由于 CGroup v2 的内存保护是分层的，kubelet 还会配置祖先 CGroup。它在 kubepods 根 CGroup 上将 memory.min 设置为 Guaranteed 和 Burstable Pod 的内存 requests 之和；在 kubepods 根 CGroup 和 Burstable QoS CGroup 上将 memory.low 设置为 Burstable Pod 的内存 requests 之和。如果没有这种祖先覆盖，按 Pod 和按容器的保护将无法生效。

对于 Guaranteed Pod，其内存 requests 等于 limits。在 memoryReservationPolicy: TieredReservation 下，memory.min 因此等于 memory.max。对于使用大量页缓存的工作负载，内核可能无法在 cgroup 达到 memory.max 之前回收足够的页缓存，从而导致 OOM 终止。请调整内存 limit 的大小，为页缓存预留足够的缓冲空间。

## 禁用或回滚 Memory QoS

要禁用 Memory QoS，请将 MemoryQoS 特性门控设置为 false，确保 memoryReservationPolicy 未设置或设置为 None，然后重启 kubelet。启动时，kubelet 会将 kubepods 根 CGroup 上的 memory.min 和 memory.low、以及 Burstable QoS CGroup 上的 memory.low 重置为零。Pod 级和容器级的 memory.min、memory.low 值可以保留，但由于对应的祖先保护为零，这些值不起作用。

当 Memory QoS 禁用时，每当容器运行时将资源配置应用到新的、重启的或原地调整大小的容器时，kubelet 会将 memory.high 设置为 max。对于已经在运行但未被重启或调整大小的容器，其之前的 memory.high 值可以保留，直到下次重启或原地调整大小为止。

## 系统要求

Memory QoS 需要使用 CGroup v2 的 Linux 系统。推荐使用 5.9 或更高版本的内核，因为在旧版本的内核上，memory.high 节流可能会触发一个已知的 livelock bug。如果在较旧的内核上启用了 MemoryQoS 特性门控，kubelet 在启动时会记录一条警告日志。
