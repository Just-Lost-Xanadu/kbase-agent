# Kubernetes · 资源装箱

在 kube-scheduler 的调度插件 NodeResourcesFit 中存在两种支持资源装箱（bin packing）的策略：MostAllocated 和 RequestedToCapacityRatio。

## 使用 MostAllocated 策略启用资源装箱

MostAllocated 策略基于资源的利用率来为节点计分，优选分配比率较高的节点。针对每种资源类型，你可以设置一个权重值以改变其对节点得分的影响。

通过此配置，节点使用所有四种资源的利用率加权平均进行评分。因为 intel.com/foo 和 intel.com/bar 各自具有 3 的权重，而 CPU 和内存的权重为 1，这些扩展资源的利用率对最终节点分数的影响是其他资源的三倍。调度器选择得分最高的节点，旨在将 Pod 调度到利用率较高的节点上。这有助于准备缩容利用率最低的节点。

## 使用 RequestedToCapacityRatio 策略来启用资源装箱

RequestedToCapacityRatio 策略允许用户基于请求值与容量的比率，针对参与节点计分的每类资源设置权重。这一策略使得用户可以使用合适的参数来对扩展资源执行装箱操作，进而提升大规模集群中稀有资源的利用率。此策略根据所分配资源的一个配置函数来评价节点。NodeResourcesFit 计分函数中的 RequestedToCapacityRatio 可以通过 scoringStrategy 字段来控制。在 scoringStrategy 字段中，你可以配置两个参数：requestedToCapacityRatio 和 resources。requestedToCapacityRatio 参数中的 shape 设置使得用户能够调整函数的算法，基于 utilization 和 score 值计算最少请求或最多请求。resources 参数中包含计分过程中需要考虑的资源的 name，以及对应的 weight，后者指定了每个资源的权重。

要将 CPU 和内存包含在此评分策略中，可将它们添加到 resources 列表中。请注意，列表中的所有资源共享相同的 shape 函数，因此这样做也会对这些资源应用相同的装箱曲线。

使用 kube-scheduler 标志 --config=/path/to/config/file 引用 KubeSchedulerConfiguration 文件，可以将配置传递给调度器。

## 调整计分函数

shape 用于指定 RequestedToCapacityRatio 函数的行为。

weight 参数是可选的，如果未指定，则设置为 1。同时，weight 不能设置为负值。
