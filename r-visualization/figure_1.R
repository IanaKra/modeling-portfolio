# Подключаем необходимые библиотеки
library(ggplot2)
library(tikzDevice)
library(purrr)
library(dplyr)

# Устанавливаем опции для tikzDevice
options(tikzDocumentDeclaration = "\\documentclass{standalone}")
options(tikzLatexPackages = c("\\usepackage{tikz}", "\\usepackage{amsmath}", "\\usepackage{pgfplots}", "\\usepackage[utf8]{inputenc}","\\usepackage[T2A]{fontenc}","\\usepackage[russian]{babel}"))

# Задаем имя выходного файла
output_file <- "figure_1.tex"

# Параметры для генерации данных
N <- 500
mu <- 0
sigma <- 1

# Генерация данных без оператора %>%
random_samples <- map(1:N, function(i) rnorm(i, mean = mu, sd = sigma))
sample_means <- map_dbl(random_samples, mean)

# Создаем data frame вручную
means <- data.frame(
  n = 1:length(sample_means),
  mean = sample_means
)

# Создаем tikz-устройство
tikz(file = output_file, width = 6, height = 4, standAlone = TRUE)

# Создание ggplot2 графика
p <- ggplot(means, aes(x = n, y = mean)) +
  geom_point(size = 2, shape = 21, fill = "skyblue", color = "darkblue", stroke = 1) +
  geom_hline(aes(yintercept = mean(means$mean), color = "Среднее", linetype = "Среднее"), size = 1.5) +
  scale_color_manual(values = c("Среднее" = "red"), name = NULL) +
  scale_linetype_manual(values = c("Среднее" = "dashed"), name = NULL) +
  labs(
    x = "Номер выборки",
    y = "Среднее значение",
    title = "Заголовок графика"
  )

print(p)

# Закрываем tikz-устройство
dev.off()

# Сообщение об успешном сохранении
cat(paste("TikZ figure saved to ", output_file, "\n"))