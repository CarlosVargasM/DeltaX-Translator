package com.deltax.translator

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.*
import android.graphics.drawable.*
import android.os.Build
import android.util.Base64
import android.view.View
import android.view.WindowInsets
import android.widget.Button
import android.widget.ImageView

/** Night glass look: 8 dp spacing, four text sizes, layered cards over a full-screen image. No behaviour. */
object NightGlass {
    /** The only text sizes (sp): labels, body, heading, title. */
    const val LABEL = 14f
    const val BODY = 16f
    const val HEADING = 24f
    const val TITLE = 32f
    const val NIGHT = 0xFF08140E.toInt()
    const val INK = 0xFFF4F8F0.toInt()
    const val SOFT = 0xFFD3DFD2.toInt()
    const val LEAF = 0xFFB8D58B.toInt()
    fun dp(context: Context, value: Int): Int = (value * context.resources.displayMetrics.density + 0.5f).toInt()

    /** Translucent card with a light edge; front cards are denser than the ones behind. */
    fun card(context: Context, radius: Int, front: Boolean): GradientDrawable {
        val alpha = if (front) 0xD9000000.toInt() else 0x99000000.toInt()
        return GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(alpha or 0x3A5A4A, alpha or 0x142A20)).apply {
            cornerRadius = dp(context, radius).toFloat(); setStroke(dp(context, 1), 0x52FFFFFF)
        }
    }
    fun button(view: Button, primary: Boolean) {
        val context = view.context
        val face: Drawable = if (primary) LeafFace(BitmapFactory.decodeResource(context.resources, R.drawable.leaf_texture), dp(context, 16).toFloat()) else card(context, 16, true)
        view.background = RippleDrawable(ColorStateList.valueOf(0x55B8D58B), face, null)
        view.backgroundTintList = null
        view.stateListAnimator = null
        view.isAllCaps = false
        view.textSize = if (primary) BODY else LABEL
        view.typeface = Typeface.DEFAULT_BOLD
        view.setTextColor(INK)
        view.setPadding(dp(context, 8), 0, dp(context, 8), 0)
        view.minWidth = 0; view.minimumWidth = 0
    }
    /** Original logo, never recoloured, on a plate of its own paper colour. */
    fun logo(context: Context): ImageView = ImageView(context).apply {
        val bytes = context.assets.open("deltax-logo.jpg.b64").use { Base64.decode(it.readBytes(), Base64.DEFAULT) }
        val image = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
        setImageBitmap(image)
        contentDescription = "DeltaX"
        scaleType = ImageView.ScaleType.FIT_CENTER
        background = GradientDrawable().apply { setColor(image.getPixel(2, 2)); cornerRadius = dp(context, 16).toFloat() }
        setPadding(dp(context, 8), dp(context, 8), dp(context, 8), dp(context, 8))
    }
    /** Keeps content clear of the status bar, the navigation bar and the keyboard. */
    fun clearOfBars(view: View) {
        view.setOnApplyWindowInsetsListener { v, insets ->
            if (Build.VERSION.SDK_INT >= 30) {
                val bars = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
                v.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            } else {
                @Suppress("DEPRECATION")
                v.setPadding(insets.systemWindowInsetLeft, insets.systemWindowInsetTop, insets.systemWindowInsetRight, insets.systemWindowInsetBottom)
            }
            insets
        }
    }
    private class LeafFace(private val image: Bitmap?, private val radius: Float) : Drawable() {
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
        override fun draw(canvas: Canvas) {
            val area = RectF(bounds)
            val shape = Path().apply { addRoundRect(area, radius, radius, Path.Direction.CW) }
            val saved = canvas.save()
            canvas.clipPath(shape)
            canvas.drawColor(0xFF31532B.toInt())
            image?.let { paint.color = Color.WHITE; canvas.drawBitmap(it, null, area, paint) }
            paint.color = 0x66203816
            canvas.drawRect(area, paint)
            canvas.restoreToCount(saved)
        }
        override fun setAlpha(alpha: Int) {}
        override fun setColorFilter(filter: ColorFilter?) {}
        @Deprecated("Deprecated in Java") override fun getOpacity(): Int = PixelFormat.TRANSLUCENT
    }
    /** Full-screen image, centre-cropped, with soft light near the top. */
    class Scene(context: Context) : Drawable() {
        private val image: Bitmap? = BitmapFactory.decodeResource(context.resources, R.drawable.night_canopy, BitmapFactory.Options().apply { inPreferredConfig = Bitmap.Config.RGB_565 })
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
        override fun draw(canvas: Canvas) {
            val area = RectF(bounds)
            if (area.isEmpty) return
            canvas.drawColor(NIGHT)
            paint.shader = null
            image?.let {
                val scale = maxOf(area.width() / it.width, area.height() / it.height)
                val w = it.width * scale
                val h = it.height * scale
                val left = area.centerX() - w / 2
                val top = area.centerY() - h / 2
                canvas.save(); canvas.clipRect(area); canvas.drawBitmap(it, null, RectF(left, top, left + w, top + h), paint); canvas.restore()
            }
            paint.shader = LinearGradient(0f, area.top, 0f, area.bottom, intArrayOf(0x9908140E.toInt(), 0x3308140E, 0xCC08140E.toInt()), floatArrayOf(0f, .4f, 1f), Shader.TileMode.CLAMP)
            canvas.drawRect(area, paint)
            paint.shader = RadialGradient(area.left + area.width() * .56f, area.top + area.height() * .24f, maxOf(1f, area.width() * .8f), 0x40D9F0D8, 0x00D9F0D8, Shader.TileMode.CLAMP)
            canvas.drawRect(area, paint)
        }
        override fun setAlpha(alpha: Int) {}
        override fun setColorFilter(filter: ColorFilter?) {}
        @Deprecated("Deprecated in Java") override fun getOpacity(): Int = PixelFormat.OPAQUE
    }
}
