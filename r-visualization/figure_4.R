# Подключаем необходимые библиотеки
library(ggplot2)
library(tikzDevice)
library(dplyr)

# Устанавливаем опции для tikzDevice
options(tikzDocumentDeclaration = "\\documentclass{standalone}")
options(tikzLatexPackages = c("\\usepackage{tikz}", "\\usepackage{amsmath}", "\\usepackage{pgfplots}", "\\usepackage[utf8]{inputenc}","\\usepackage[T2A]{fontenc}","\\usepackage[russian]{babel}"))

# Задаем имя выходного файла
output_file <- "figure_4.tex"

#Данные
set.seed(1)
n1 <- 1000
n2 <- 1000
pvs.norm <- rep(0, 11)
pvs.welch <- rep(0, 11)

for (mu in 170:180) {
  boys <- rnorm(n1, 175, 5)
  girls <- rnorm(n2, mu, 3)
  t <- (mean(boys) - mean(girls)) /
    sqrt(
      (var(boys) * (n1 - 1) / n1)^2 / n1 +
        (var(girls) * (n2 - 1) / n2)^2 / n2
    )
  pvs.norm[mu - 169] <- (1 - pnorm(abs(t))) * 2
  t <- t.test(
    boys,
    girls,
    "two.sided",
    var.equal = FALSE,
    paired = FALSE
  )
  pvs.welch[mu - 169] <- t$p.value
}

pvalues <- tibble(
  height = rep(170:180, 2),
  pv = c(pvs.norm, pvs.welch),
  type = c(rep("norm", 11), rep("welch", 11))
)

# График
p <- ggplot(pvalues, aes(x = height, y = pv, color = type, shape = type)) +
  # Увеличение размера точки для лучшей видимости
  geom_point(size = 3) +
  # Цвета заливки
  scale_color_manual(values = c("norm" = "#00CC00", "welch" = "#FF0000")) +
  # Фигуры для категорий
  scale_shape_manual(values = c("norm" = 4, "welch" = 3)) +
  labs(
    x = "Рост (см)", y = "p-значение", color = "Тип текста", shape = "Тип текста",
    title = "Сравнение p-значений для t-критериев"
  ) +
  theme_bw() +
  theme(
    # Изменение шрифта и размера для всего текста
    text = element_text(family = "serif", size = 10),
    # Изменение размера и выравнивания заголовка
    plot.title = element_text(size = 12, hjust = 0.5)
  )


# Создаем tikz-устройство
tikz(file = output_file, width = 8, height = 5, standAlone = TRUE)
print(p)
dev.off()


# Сообщение об успешном сохранении
cat(paste("TikZ figure saved to ", output_file, "\n"))
