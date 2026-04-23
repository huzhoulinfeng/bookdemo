# # ========== 第1部分：导入工具包 ==========
# import torch
# import torch.nn as nn
# import torch.optim as optim
# from torch.utils.data import DataLoader
# from torchvision import datasets, transforms
# import matplotlib.pyplot as plt
#
# # ========== 第2部分：准备数据 ==========
# # 定义数据预处理：把图片转成张量，并归一化
# transform = transforms.Compose([
#     transforms.ToTensor(),  # 图片 -> 数字矩阵 (0-255 -> 0-1)
#     transforms.Normalize((0.1307,), (0.3081,))  # 标准化，让数据分布更稳定
# ])
#
# # 下载训练集（6万张手写数字图片）
# train_dataset = datasets.MNIST(root='./data', train=True, download=True, transform=transform)
# # 下载测试集（1万张图片，用来检验效果）
# test_dataset = datasets.MNIST(root='./data', train=False, download=True, transform=transform)
#
# # 把数据分成一小批一小批，一次处理64张（节省内存，加速训练）
# train_loader = DataLoader(train_dataset, batch_size=64, shuffle=True)
# test_loader = DataLoader(test_dataset, batch_size=64, shuffle=False)
#
#
# # ========== 第3部分：定义模型结构 ==========
# class SimpleNN(nn.Module):
#     def __init__(self):
#         super(SimpleNN, self).__init__()
#         # 一个简单的神经网络：输入层 -> 隐藏层 -> 输出层
#         self.fc1 = nn.Linear(28 * 28, 128)  # 输入28x28=784个像素点，输出128个特征
#         self.fc2 = nn.Linear(128, 64)  # 128个特征 -> 64个特征
#         self.fc3 = nn.Linear(64, 10)  # 64个特征 -> 输出10个数字(0-9的概率)
#         self.relu = nn.ReLU()  # 激活函数，让网络能学习非线性关系
#
#     def forward(self, x):
#         # 数据流经网络的路径
#         x = x.view(-1, 28 * 28)  # 把28x28的图片拉平成784的一维数组
#         x = self.relu(self.fc1(x))  # 第一层 -> 激活
#         x = self.relu(self.fc2(x))  # 第二层 -> 激活
#         x = self.fc3(x)  # 输出层（不激活，因为后面用CrossEntropyLoss）
#         return x
#
#
# # ========== 第4部分：设置训练参数 ==========
# model = SimpleNN()  # 创建模型实例
# criterion = nn.CrossEntropyLoss()  # 损失函数：衡量预测值和真实值的差距
# optimizer = optim.Adam(model.parameters(), lr=0.001)  # 优化器：根据差距调整参数
# epochs = 3  # 训练3轮（每轮看一遍全部数据）
#
# # ========== 第5部分：开始训练！ ==========
# print("开始训练...")
# for epoch in range(epochs):
#     running_loss = 0.0
#     for i, (images, labels) in enumerate(train_loader):
#         # 1. 清空之前的梯度
#         optimizer.zero_grad()
#
#         # 2. 前向传播：把图片放进模型，得到预测结果
#         outputs = model(images)
#
#         # 3. 计算损失：预测结果 vs 真实标签
#         loss = criterion(outputs, labels)
#
#         # 4. 反向传播：计算梯度（误差如何反向传递）
#         loss.backward()
#
#         # 5. 更新参数：根据梯度调整模型的权重
#         optimizer.step()
#
#         # 每100批打印一次损失
#         running_loss += loss.item()
#         if i % 100 == 99:
#             print(f'轮次 [{epoch + 1}/{epochs}], 批次 [{i + 1}], 损失: {running_loss / 100:.4f}')
#             running_loss = 0.0
#
# print("训练完成！")
#
# # ========== 第6部分：评估效果 ==========
# correct = 0
# total = 0
# with torch.no_grad():  # 评估时不计算梯度（省内存）
#     for images, labels in test_loader:
#         outputs = model(images)
#         _, predicted = torch.max(outputs.data, 1)  # 取出概率最大的那个数字
#         total += labels.size(0)
#         correct += (predicted == labels).sum().item()
#
# print(f'测试集准确率: {100 * correct / total:.2f}%')
#
# # ========== 第7部分：保存模型 ==========
# torch.save(model.state_dict(), 'my_first_model.pth')
# print("模型已保存为 my_first_model.pth")