# Подключаем необходимые библиотеки
library(ggplot2)
library(tidyverse)
library(tikzDevice)

# Устанавливаем опции для tikzDevice
options(tikzDocumentDeclaration = "\\documentclass{standalone}")
options(tikzLatexPackages = c("\\usepackage{tikz}", "\\usepackage{amsmath}", "\\usepackage{pgfplots}", "\\usepackage[utf8]{inputenc}", "\\usepackage[T2A]{fontenc}", "\\usepackage[russian]{babel}", "\\usepackage{pgfplots}"))
options(tikzDefaultEngine = "pdftex") # Use pdftex


# Задаем имя выходного файла
output_file <- "figure_5.tex"

# Данные
set.seed(1)
sample_sizes <- c(10, 50, 100, 500)
df <- 50

# Создание датафрейма
data <- map_dfr(sample_sizes, ~ tibble(n = .x, x = rchisq(.x, df)))

# Функция для теоретической функции распределения
theoretical_cdf <- function(x, df) pchisq(x, df)

# Создание графика
grid_plot <- ggplot(data, aes(x = x)) +
  geom_function(
    fun = theoretical_cdf,
    args = list(df = df),
    color = "red",
    linewidth = 1,
    aes(group = NULL),
    n = 1000
  ) +
  stat_ecdf(
    aes(group = n, color = "Эмпирическая функция"),
    linewidth = 1
  ) +
  facet_wrap(~ n, nrow = 2, ncol = 2) +
  labs(
    title = "Эмпирические и теоретические функции распределения χ²(50)",
    subtitle = "Демонстрация теоремы Гливенко-Кантелли",
    color = NULL
  ) +
  geom_hline(yintercept = 0, linetype = "dashed", color = "gray") +
  geom_hline(yintercept = 1, linetype = "dashed", color = "gray") +
  theme_bw() +
  scale_color_manual(values = c("Теоретическая функция" = "red", "Эмпирическая функция" = "blue"), name = NULL) +
  theme(
    panel.grid.major = element_blank(),
    panel.grid.minor = element_blank(),
    axis.title = element_blank(),
    legend.position = "bottom",
    text = element_text(family = "serif", size = 10),
    plot.title = element_text(size = 12, hjust = 0.5),
    legend.title = element_blank()
  )


# Создаем tikz-устройство
tikz(file = output_file, width = 8, height = 6, standAlone = TRUE, engine = getOption("tikzDefaultEngine"))
print(grid_plot)
dev.off()

# Сообщение об успешном сохранении
cat(paste("TikZ figure saved to ", output_file, "\n"))