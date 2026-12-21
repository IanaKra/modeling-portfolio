# Подключаем необходимые библиотеки
library(ggplot2)
library(tikzDevice)

# Устанавливаем опции для tikzDevice
options(tikzDocumentDeclaration = "\\documentclass{standalone}")
options(tikzLatexPackages = c("\\usepackage{tikz}", "\\usepackage{amsmath}", "\\usepackage{pgfplots}", "\\usepackage[utf8]{inputenc}","\\usepackage[T2A]{fontenc}","\\usepackage[russian]{babel}"))

# Задаем имя выходного файла
output_file <- "figure_2.tex"

# Данные
set.seed(1)
x <- seq(-4, 4, length.out = 200)
y <- dnorm(x)
df <- data.frame(x, y)

# Данные для закрашивания - два отдельных датафрейма для каждой области
df_ribbon_area_left <- df[x >= 2, ]
df_ribbon_area_left$ymin <- 0
df_ribbon_area_left$ymax <- df_ribbon_area_left$y

df_ribbon_area_right <- df[x <= -2, ]
df_ribbon_area_right$ymin <- 0
df_ribbon_area_right$ymax <- df_ribbon_area_right$y

# Данные для текста
text_df <- data.frame(
  x = c(-2, 2),
  y = dnorm(c(-2, 2)),
  label = c("-abs(T(x))", "abs(T(x))")
)

# Координаты для точек
x_coords <- c(-2, 2)
y_coords <- dnorm(c(-2, 2))

# Создаем tikz-устройство
tikz(file = output_file, width = 6, height = 4, standAlone = TRUE)

# График
p <- ggplot(df, aes(x = x, y = y)) +
  # Добавили geom_line с легендой
  geom_line(aes(color = "pdf(x)"), size = 1) + 
  # Легенда для линии
  scale_color_manual(values = c("pdf(x)" = "blue"), name = NULL) +
  geom_ribbon(	data = df_ribbon_area_left, 
               aes(x = x, ymin = ymin, ymax = ymax, fill = "area"), 
               alpha = 0.5) +
  geom_ribbon(	data = df_ribbon_area_right, 
               aes(x = x, ymin = ymin, ymax = ymax, fill = "area"), 
               alpha = 0.5) + 
  geom_text(	data = text_df, aes(x = x, y = y, label = label), vjust = -0.8, hjust = 0.5, 
             parse = TRUE) +
  scale_fill_manual(values = c("area" = "lightblue"),
                    name = "",
                    labels = c("p-value")) +
  theme_bw() +
  geom_point(data = data.frame(x = x_coords, y = y_coords), color = "black") +
  labs(title = "Плотность стандартного нормального распределения") +
  theme(
    axis.ticks = element_blank(),
    axis.title = element_blank(),
    axis.text.y = element_blank(),
    legend.position = "bottom",
    # Изменение шрифта и размера для всего текста
    text = element_text(family = "serif", size = 10),
    # Изменение размера и выравнивания заголовка
    plot.title = element_text(size = 12, hjust = 0.5) 
  )

print(p)

# Закрываем tikz-устройство
dev.off()

# Сообщение об успешном сохранении
cat(paste("TikZ figure saved to ", output_file, "\n"))