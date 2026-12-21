# Подключаем необходимые библиотеки
library(ggplot2)
library(tikzDevice)
library(purrr)
library(dplyr)

# Устанавливаем опции для tikzDevice
options(tikzDocumentDeclaration = "\\documentclass{standalone}")
options(tikzLatexPackages = c("\\usepackage{tikz}", "\\usepackage{amsmath}", "\\usepackage{pgfplots}", "\\usepackage[utf8]{inputenc}","\\usepackage[T2A]{fontenc}","\\usepackage[russian]{babel}"))

# Задаем имя выходного файла
output_file <- "figure_3.tex"


#Данные
set.seed(1)
sigma0 <- 1
mu0 <- 0
n <- 100
N <- 100

#Функции
z <- function(xx) sqrt(length(xx)) * (mean(xx) - mu0) / sigma0
pv <- function(z) 2 * (1 - pnorm(abs(z)))

#Генерация значений p
pvalues <- replicate(N, rnorm(n), simplify = FALSE) %>% 
  map_dbl(z) %>% 
  map_dbl(pv) %>% 
  tibble(pv = .)

# График гистограммы
histogram_plot <- ggplot(pvalues, aes(x = pv, y = ..density..)) +
  geom_histogram(bins = 10, fill = "grey", color = "black", alpha = 0.4, size = 0.2) +
  labs(x = "p-значения", y = "Плотность", title = "Гистограмма p-значений") +
  theme_bw() +
  theme(
    text = element_text(family = "serif", size = 10),
    plot.title = element_text(size = 12, hjust = 0.5)
  )

# График QQ-plot
qq_plot <- ggplot(pvalues, aes(sample = pv)) +
  stat_qq(distribution = qunif) +
  stat_qq_line(distribution = qunif, color = "red") +
  labs(  x = "Теоретические квантили", y = "Выборочные квантили", 
         title = "QQ-график p-значений") +
  theme_bw() +
  theme(
    text = element_text(family = "serif", size = 10),
    plot.title = element_text(size = 12, hjust = 0.5)
  )

# Сохранение в TikZ
tikz(file = output_file, width = 10, height = 4, standAlone = TRUE)

# Печать графиков, располагая их рядом
grid::grid.newpage()
grid::pushViewport(grid::viewport(layout = grid::grid.layout(1, 2)))

print(histogram_plot, vp = grid::viewport(layout.pos.row = 1, layout.pos.col = 1))
print(qq_plot, vp = grid::viewport(layout.pos.row = 1, layout.pos.col = 2))

dev.off()


# Сообщение об успешном сохранении
cat(paste("TikZ figure saved to ", output_file, "\n"))