# Run from the repo with Rscript tests/check_exports.R path/to/examples
# The examples directory comes from scripts/package_preview.py.
verify_palette <- function(path) {
  palette <- new.env(parent = baseenv())
  sys.source(path, envir = palette)
  expected <- read.csv(sub("[.]R$", ".csv", path), colClasses = "character")$Hex
  name <- sub("[.]R$", "", basename(path))
  stopifnot(
    identical(palette$barfbow_palette_name, name),
    identical(palette[[name]], expected),
    identical(palette$barfbow_palette, expected),
    identical(palette$barfbow_colors(), expected),
    identical(palette$barfbow_colors(reverse = TRUE), rev(expected)),
    identical(palette$scale_color_barfbow, palette$scale_colour_barfbow)
  )

  points <- data.frame(x = 1:3, y = 3:1, group = factor(1:3))
  discrete <- ggplot2::ggplot(points, ggplot2::aes(x, y, colour = group, fill = group)) +
    ggplot2::geom_point(shape = 21) +
    palette$scale_colour_barfbow() +
    palette$scale_fill_barfbow(reverse = TRUE)
  mapped <- ggplot2::ggplot_build(discrete)$data[[1]]
  stopifnot(
    identical(unname(mapped$colour), expected[1:3]),
    identical(unname(mapped$fill), rev(expected)[1:3])
  )

  continuous <- ggplot2::ggplot(points, ggplot2::aes(x, y, colour = x, fill = x)) +
    ggplot2::geom_point(shape = 21) +
    palette$scale_color_barfbow(discrete = FALSE, reverse = TRUE) +
    palette$scale_fill_barfbow(discrete = FALSE)
  mapped <- ggplot2::ggplot_build(continuous)$data[[1]]
  endpoints <- expected[c(1, length(expected))]
  stopifnot(
    identical(toupper(unname(mapped$colour[c(1, 3)])), rev(endpoints)),
    identical(toupper(unname(mapped$fill[c(1, 3)])), endpoints)
  )
  message(name, " passed with ", length(expected), " samples")
}

check_exports <- function(directory) {
  files <- list.files(directory, pattern = "[.]R$", full.names = TRUE, recursive = TRUE)
  stopifnot(length(files) == 7)
  for (path in files) verify_palette(path)
}

if (sys.nframe() == 0L) {
  args <- commandArgs(trailingOnly = TRUE)
  stopifnot(length(args) == 1L)
  check_exports(args[[1]])
}
